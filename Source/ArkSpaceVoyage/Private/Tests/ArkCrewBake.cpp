#include "ArkCrewPose.h"

#if WITH_EDITOR
#include "Animation/AnimSequence.h"
#include "Animation/AnimData/IAnimationDataModel.h"
#include "Animation/Skeleton.h"
#include "AssetCompilingManager.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Engine/SkeletalMesh.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "MaterialDomain.h"
#include "Materials/Material.h"
#include "MeshDescription.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/SecureHash.h"
#include "ReferenceSkeleton.h"
#include "SkeletalMeshAttributes.h"
#include "StaticToSkeletalMeshConverter.h"
#include "UObject/SavePackage.h"

DEFINE_LOG_CATEGORY_STATIC(LogArkCrew, Log, All);

namespace ArkCrewBake
{
    const FString Base(TEXT("/Game/Voyage/Interior/SuspendedCity/"));
    const FName Slot(TEXT("M_CT_People"));

    struct FPoint
    {
        FVector3f P;
        FVector3f N;
        float T[4];
        FVector2f UV;
        FVector2f Layer;
        float Color[4];
        float Skin[8];
    };
    static_assert(sizeof(FPoint) == 104);

    // Blender 已按完整角点属性焊接，不能在这里仅按坐标再次合并。
    bool ReadGeometry(const FString& File, const FReferenceSkeleton& Ref, FMeshDescription& Desc)
    {
        TUniquePtr<FArchive> Reader(IFileManager::Get().CreateFileReader(*File));
        if (!Reader) return false;
        uint32 Magic = 0, Bones = 0, Points = 0, Triangles = 0;
        *Reader << Magic << Bones << Points << Triangles;
        if (Magic != 0x32524353 || Bones != uint32(Ref.GetNum()) || !Points || !Triangles ||
            Points > 100000 || Triangles > 100000 ||
            Reader->TotalSize() != int64(16 + Bones * 68 + Points * sizeof(FPoint) + Triangles * 12)) return false;
        FSkeletalMeshAttributes Attr(Desc);
        Attr.Register();
        Attr.GetVertexInstanceUVs().SetNumChannels(2);
        for (int32 I = 0; I < Ref.GetNum(); ++I)
        {
            ANSICHAR Name[64] = {};
            int32 Parent = INDEX_NONE;
            Reader->Serialize(Name, sizeof(Name));
            *Reader << Parent;
            if (Name[63] || FName(UTF8_TO_TCHAR(Name)) != Ref.GetBoneName(I) ||
                Parent != Ref.GetParentIndex(I)) return false;
            const FBoneID Bone = Attr.CreateBone();
            Attr.GetBoneNames()[Bone] = Ref.GetBoneName(I);
            Attr.GetBoneParentIndices()[Bone] = Parent;
            Attr.GetBonePoses()[Bone] = Ref.GetRefBonePose()[I];
        }
        TArray<FPoint> Data;
        TArray<uint32> Ids;
        Data.SetNumUninitialized(Points);
        Ids.SetNumUninitialized(Triangles * 3);
        Reader->Serialize(Data.GetData(), sizeof(FPoint) * Points);
        Reader->Serialize(Ids.GetData(), sizeof(uint32) * Ids.Num());
        if (Reader->IsError() || !Reader->AtEnd()) return false;

        const FPolygonGroupID Group = Desc.CreatePolygonGroup();
        Attr.GetPolygonGroupMaterialSlotNames()[Group] = Slot;
        auto Positions = Attr.GetVertexPositions();
        auto Skin = Attr.GetVertexSkinWeights();
        TArray<FVertexID> Vertices;
        Vertices.Reserve(Points);
        for (const FPoint& V : Data)
        {
            if (V.P.ContainsNaN() || V.N.ContainsNaN() || V.UV.ContainsNaN() || V.Layer.ContainsNaN()) return false;
            const FVertexID Index = Desc.CreateVertex();
            Vertices.Add(Index);
            Positions[Index] = V.P;
            TArray<UE::AnimationCore::FBoneWeight, TInlineAllocator<4>> Weights;
            float Total = 0.f;
            for (int32 J = 0; J < 8; J += 2)
            {
                const float Weight = V.Skin[J + 1];
                if (!FMath::IsFinite(Weight) || !FMath::IsFinite(V.Skin[J]) || Weight < 0.f || Weight > 1.f ||
                    V.Skin[J] < 0.f || V.Skin[J] >= Bones || FMath::TruncToFloat(V.Skin[J]) != V.Skin[J]) return false;
                if (Weight > 0.f) Weights.Emplace(uint16(V.Skin[J]), Weight);
                Total += Weight;
            }
            if (!FMath::IsNearlyEqual(Total, 1.f, 0.00001f)) return false;
            Skin.Set(Index, MakeArrayView(Weights));
        }
        auto Normals = Attr.GetVertexInstanceNormals();
        auto Tangents = Attr.GetVertexInstanceTangents();
        auto Signs = Attr.GetVertexInstanceBinormalSigns();
        auto Colors = Attr.GetVertexInstanceColors();
        auto UVs = Attr.GetVertexInstanceUVs();
        for (int32 I = 0; I < Ids.Num(); I += 3)
        {
            FVertexInstanceID Corners[3];
            for (int32 J = 0; J < 3; ++J)
            {
                const uint32 Index = Ids[I + J];
                if (Index >= Points) return false;
                const FPoint& V = Data[Index];
                const FVertexInstanceID C = Desc.CreateVertexInstance(Vertices[Index]);
                Corners[J] = C;
                Normals[C] = V.N;
                Tangents[C] = FVector3f(V.T[0], V.T[1], V.T[2]);
                Signs[C] = V.T[3];
                Colors[C] = FVector4f(V.Color[0], V.Color[1], V.Color[2], V.Color[3]);
                UVs.Set(C, 0, V.UV);
                UVs.Set(C, 1, V.Layer);
            }
            Desc.CreateTriangle(Group, MakeArrayView(Corners));
        }
        return true;
    }

    template <typename T>
    T* CreateCrewAsset(const FString& Name)
    {
        const FString Path = Base + TEXT("Crew/") + Name;
        if (FPackageName::DoesPackageExist(Path) || FindPackage(nullptr, *Path)) return nullptr;
        UPackage* Package = CreatePackage(*Path);
        Package->FullyLoad();
        return NewObject<T>(Package, FName(*Name), RF_Public | RF_Standalone | RF_Transactional);
    }

    bool Save(UObject* Asset)
    {
        UPackage* Package = Asset->GetPackage();
        const FString Path = FPackageName::LongPackageNameToFilename(
            Package->GetName(), FPackageName::GetAssetPackageExtension());
        if (FPaths::FileExists(Path)) return false;
        FAssetRegistryModule::AssetCreated(Asset);
        FSavePackageArgs Args;
        Args.TopLevelFlags = RF_Public | RF_Standalone;
        return UPackage::SavePackage(Package, Asset, *Path, Args);
    }

    USkeletalMesh* BuildMesh(const FString& Id, const FReferenceSkeleton& Ref, const FString& Folder)
    {
        FMeshDescription Desc;
        if (!ReadGeometry(Folder / (Id + TEXT(".mesh")), Ref, Desc)) return nullptr;
        USkeletalMesh* Mesh = CreateCrewAsset<USkeletalMesh>(TEXT("SK_") + Id);
        USkeleton* Rig = CreateCrewAsset<USkeleton>(TEXT("Rig_") + Id);
        if (!Mesh || !Rig) return nullptr;
        TArray<const FMeshDescription*> Lods{&Desc};
        TArray<FSkeletalMaterial> Materials;
        Materials.Emplace(UMaterial::GetDefaultMaterial(MD_Surface), Slot, Slot);
        FStaticToSkeletalMeshConverter::FInitializationParams Options;
        Options.Materials = Materials;
        Options.bRecomputeTangents = false;
        Options.bRecomputeNormals = false;
        if (!FStaticToSkeletalMeshConverter::InitializeSkeletalMeshFromMeshDescriptions(
            Mesh, Lods, Ref, Options)) return nullptr;
        Mesh->SetHasVertexColors(true);
        Mesh->SetVertexColorGuid(FGuid::NewGuid());
        Mesh->SetSkeleton(Rig);
        if (!Rig->MergeAllBonesToBoneTree(Mesh)) return nullptr;
        Rig->SetPreviewMesh(Mesh);
        Mesh->SetPositiveBoundsExtension(FVector(45.));
        Mesh->SetNegativeBoundsExtension(FVector(45.));
        FAssetCompilingManager::Get().FinishAllCompilation();
        return Mesh;
    }

    using FSourceKeys = TArray<TArray<FTransform>>;

    // 逐骨骼保存原始动画的局部关键帧，常量通道按首帧折叠。
    bool ReadKeys(UAnimSequence& Clip, const FReferenceSkeleton& Ref, FSourceKeys& Keys, UArkCrewPose* Output)
    {
        IAnimationDataModel* Model = Clip.GetDataModel();
        if (!Model || Model->GetNumberOfKeys() != 288 || Model->GetFrameRate() != FFrameRate(24,1)) return false;
        TArray<FName> Names;
        Model->GetBoneTrackNames(Names);
        if (Names.Num() != Ref.GetNum()) return false;
        if (Output)
        {
            Output->Frames = Model->GetNumberOfKeys();
            Output->Rate = Model->GetFrameRate().Numerator;
        }
        for (int32 I = 0; I < Ref.GetNum(); ++I)
        {
            const FName Name = Ref.GetBoneName(I);
            if (!Names.Contains(Name)) return false;
            TArray<FTransform>& Samples = Keys.AddDefaulted_GetRef();
            Model->GetBoneTrackTransforms(Name, Samples);
            if (Samples.Num() != Model->GetNumberOfKeys()) return false;
            if (!Output) continue;
            FArkCrewTrack& Track = Output->Tracks.AddDefaulted_GetRef();
            Track.Bone = Name;
            Track.Parent = Ref.GetParentIndex(I);
            bool bFixedP = true;
            bool bFixedQ = true;
            for (const FTransform& Value : Samples)
            {
                if (Value.ContainsNaN() || !Value.GetScale3D().Equals(FVector::OneVector, 1.e-6)) return false;
                const FVector3f P(Value.GetLocation());
                const FQuat4f Q(Value.GetRotation().GetNormalized());
                Track.Positions.Add(P);
                Track.Rotations.Add(Q);
                bFixedP &= Track.Positions[0].Equals(P, 1.e-5f);
                bFixedQ &= Track.Rotations[0].Equals(Q, 1.e-7f);
            }
            if (bFixedP) Track.Positions.SetNum(1);
            if (bFixedQ) Track.Rotations.SetNum(1);
        }
        return true;
    }

    // 以原动画为准，整帧、半帧和最后一帧的停留段均逐级累乘，检查手掌和手指等末端骨骼。
    bool Compare(const FString& Id, const FSourceKeys& Keys, const UArkCrewPose& Pose)
    {
        double MaxMm = 0.;
        double MaxDeg = 0.;
        TArray<FTransform> Truth, Test;
        Truth.SetNum(Keys.Num());
        Test.SetNum(Keys.Num());
        int32 Positions = 0, Rotations = 0;
        for (const FArkCrewTrack& Track : Pose.Tracks)
        {
            Positions += Track.Positions.Num();
            Rotations += Track.Rotations.Num();
        }
        for (int32 S = 0; S < Pose.Frames * 2; ++S)
        {
            const int32 A = S / 2;
            const int32 B = FMath::Min(A + 1, Pose.Frames - 1);
            const float Weight = S % 2 ? .5f : 0.f;
            for (int32 I = 0; I < Keys.Num(); ++I)
            {
                const FArkCrewTrack& Track = Pose.Tracks[I];
                Truth[I].Blend(Keys[I][A], Keys[I][B], Weight);
                Test[I] = Track.Read(A, B, Weight);
                if (Track.Parent != INDEX_NONE)
                {
                    Truth[I] *= Truth[Track.Parent];
                    Test[I] *= Test[Track.Parent];
                }
                if (Truth[I].ContainsNaN() || Test[I].ContainsNaN()) return false;
                MaxMm = FMath::Max(MaxMm, 10. * FVector::Distance(Truth[I].GetLocation(), Test[I].GetLocation()));
                const FQuat Q = Truth[I].GetRotation().GetNormalized();
                const FQuat R = Test[I].GetRotation().GetNormalized();
                MaxDeg = FMath::Max(MaxDeg, FMath::RadiansToDegrees(Q.AngularDistance(R)));
            }
        }
        UE_LOG(LogArkCrew, Display, TEXT("动作对照 %s，骨骼 %d，姿态 %d，平移键 %d，旋转键 %d，最大偏差 %.7f 毫米，%.7f 度，来源 %s"),
            *Id, Keys.Num(), Pose.Frames * 2, Positions, Rotations, MaxMm, MaxDeg, *Pose.SourceHash);
        return MaxMm < .1 && MaxDeg < .01;
    }

    bool Process(const FString& Id, const FString& Folder, bool bBake)
    {
        const FString BodyPath = Base + TEXT("People/SK_") + Id;
        const FString ClipPath = Base + TEXT("People/AS_") + Id;
        USkeletalMesh* Body = LoadObject<USkeletalMesh>(nullptr, *BodyPath);
        UAnimSequence* Clip = LoadObject<UAnimSequence>(nullptr, *ClipPath);
        if (!Body || !Clip || !Body->GetSkeleton() || Body->GetSkeleton() != Clip->GetSkeleton()) return false;
        TArray<uint8> Source;
        if (!FFileHelper::LoadFileToArray(Source, *FPackageName::LongPackageNameToFilename(
            ClipPath, FPackageName::GetAssetPackageExtension()))) return false;
        const FString Hash = FSHA1::HashBuffer(Source.GetData(), Source.Num()).ToString().ToLower();
        const FReferenceSkeleton& Ref = Body->GetRefSkeleton();
        USkeletalMesh* Mesh = bBake ? BuildMesh(Id, Ref, Folder) :
            LoadObject<USkeletalMesh>(nullptr, *(Base + TEXT("Crew/SK_") + Id));
        if (!Mesh || !Mesh->GetSkeleton() || !Mesh->GetHasVertexColors() ||
            Mesh->GetRefSkeleton().GetNum() != Ref.GetNum() || Mesh->GetMaterials().Num() != 1) return false;
        for (int32 I = 0; I < Ref.GetNum(); ++I)
        {
            if (!Mesh->GetRefSkeleton().GetRefBonePose()[I].Equals(Ref.GetRefBonePose()[I])) return false;
        }
        UArkCrewPose* Pose = bBake ? NewObject<UArkCrewPose>(Mesh) :
            Cast<UArkCrewPose>(Mesh->GetAssetUserDataOfClass(UArkCrewPose::StaticClass()));
        if (!Pose) return false;
        if (bBake) Pose->SourceHash = Hash;
        FSourceKeys Keys;
        if (!ReadKeys(*Clip, Ref, Keys, bBake ? Pose : nullptr) ||
            !Pose->Matches(*Mesh, Hash, 288, 24) || !Compare(Id, Keys, *Pose)) return false;
        if (!bBake) return true;
        Mesh->AddAssetUserData(Pose);
        return Save(Mesh->GetSkeleton()) && Save(Mesh);
    }

    void Run()
    {
        const bool bBake = FParse::Param(FCommandLine::Get(), TEXT("ArkCrewBake"));
        if (!IsRunningCommandlet() || !(bBake || FParse::Param(FCommandLine::Get(), TEXT("ArkCrewVerify")))) return;
        const FString Folder = FPlatformMisc::GetEnvironmentVariable(TEXT("SC_CREW_DIR"));
        if ((bBake && Folder.IsEmpty()) || !Process(TEXT("Clerk"), Folder, bBake) || !Process(TEXT("Guest"), Folder, bBake))
        {
            UE_LOG(LogArkCrew, Error, TEXT("悬海城角色装配或动作复验未通过，请检查母版、目录和动作轨道"));
            return;
        }
        UE_LOG(LogArkCrew, Display, TEXT("悬海城早餐亭双人%s通过"), bBake ? TEXT("装配") : TEXT("回读"));
    }

    static FAutoConsoleCommand Command(
        TEXT("ark.CheckCityCrew"), TEXT("在独立编辑器命令进程中装配或复核早餐亭双人动作"),
        FConsoleCommandDelegate::CreateStatic(&Run));
}
#endif
