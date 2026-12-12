#include "ArkCameraPawn.h"

#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"

namespace
{
    // 与 build_star_catalogs.py 一致，三维归一化位置加线性光色和亮度。
    struct FArkStarPoint
    {
        FVector3f Position;
        uint8 Red;
        uint8 Green;
        uint8 Blue;
        uint8 Magnitude;
    };
    static_assert(sizeof(FArkStarPoint) == 16);

    bool ReadStars(const FString& Code, TArray<uint8>& Raw)
    {
        const FString File = FPaths::ProjectContentDir() / TEXT("Voyage/StellarCatalog") / (Code + TEXT(".stars"));
        return FPaths::FileExists(File) && FFileHelper::LoadFileToArray(Raw, *File)
            && !Raw.IsEmpty() && Raw.Num() % sizeof(FArkStarPoint) == 0;
    }
}

void AArkCameraPawn::PrepareRegionView(AActor* Body)
{
    RegionVolume = nullptr;
    RegionStars = nullptr;
    RegionWeight = -1.0f;
    LegacyRegionWeight = 0.0f;
    const bool bLmc = ActiveExtragalacticBody == EArkExtragalacticBody::X05_LMC;
    if (!Body || (!bLmc && ActiveExtragalacticBody != EArkExtragalacticBody::X06_Antennae)) return;
    UStaticMeshComponent* Mesh = Body->FindComponentByClass<UStaticMeshComponent>();
    if (!Mesh) return;
    RegionVolume = Mesh->CreateDynamicMaterialInstance(0);
    if (!RegionVolume) return;
    // 母版场景 01 导航点在广域盒中的归一化位置。两个场景各有比例尺，局部展示尺度按取景范围确定。
    RegionOffset = bLmc ? FVector(0.359514, -0.029183, 0.232307) : FVector(0.227187, -0.118159, 0.088216);
    RegionScale = bLmc ? 0.29f : 0.34f;
    RegionVolume->SetVectorParameterValue(TEXT("RegionPlacement"),
        FLinearColor(RegionOffset.X, RegionOffset.Y, RegionOffset.Z, RegionScale));
}

bool AArkCameraPawn::HasRegionView() const
{
    return RegionVolume && !HasLocalTour() && CurrentSector == EArkSectorKind::Extragalactic_Cruise
        && CameraMode == EArkCameraMode::OrbitBody;
}

void AArkCameraPawn::RestoreRegionView(const FArkPhotoReplayRecord& Record)
{
    if (!HasRegionView()) return;
    // 旧版蜘蛛星云始终对准星系中心，触须则使用固定的偏心机位。仅在匹配旧照时保留广域。
    const bool bLmc = ActiveExtragalacticBody == EArkExtragalacticBody::X05_LMC;
    const FVector OldCenter = bLmc ? CurrentBodyOrbitCenter :
        CurrentBodyOrbitCenter + FVector(0.145, -0.18, 0.11) * CurrentBodyOrbitRadiusCm;
    if (!Record.OrbitFocus.Equals(OldCenter, 80.0) || (bLmc && Record.OrbitDistance >= InitialView.OrbitDistance)) return;
    LegacyRegionFocus = Record.OrbitFocus;
    if (!bLmc)
    {
        // 旧版触须最近可拍到 0.92 倍半径，仅复拍时允许这个距离。
        OrbitDistance = TargetOrbitDistance = FMath::Clamp(Record.OrbitDistance,
            CurrentBodyOrbitRadiusCm * 0.92f, MaxOrbitDistance);
    }
    LegacyRegionDistance = OrbitDistance;
    LegacyRegionWeight = 1.0f;
}

void AArkCameraPawn::UpdateRegionView(float DeltaSeconds)
{
    const bool bLmc = ActiveExtragalacticBody == EArkExtragalacticBody::X05_LMC;
    const float Range = OrbitDistance / CurrentBodyOrbitRadiusCm;
    // 两条局部航线直接使用对应空间的体积和星表，跟舰距离不参与全景过渡。
    float Blend = HasLocalTour() ? 1.0f : 0.0f;
    if (HasRegionView())
    {
        if (LegacyRegionWeight > 0.0f && TargetOrbitDistance != LegacyRegionDistance)
        {
            LegacyRegionDistance = 0.0f;
            LegacyRegionWeight = FMath::Max(0.0f, LegacyRegionWeight - DeltaSeconds * 2.0f);
        }
        Blend = (1.0f - LegacyRegionWeight)
            * (1.0f - FMath::SmoothStep(bLmc ? 1.13f : 1.57f, bLmc ? 2.12f : 2.68f, Range));
        const float Focus = 1.0f - FMath::SmoothStep(bLmc ? 1.58f : 2.1f, bLmc ? 3.05f : 4.85f, Range);
        OrbitFocus = CurrentBodyOrbitCenter + RegionOffset * (CurrentBodyOrbitRadiusCm * Focus);
        if (LegacyRegionWeight > 0.0f)
        {
            OrbitFocus = FMath::Lerp(OrbitFocus, LegacyRegionFocus, LegacyRegionWeight);
        }
    }
    if (Blend == RegionWeight) return;
    RegionWeight = Blend;
    RegionVolume->SetScalarParameterValue(TEXT("RegionMix"), Blend);
    if (RegionStars) RegionStars->SetScalarParameterValue(TEXT("RegionMix"), Blend);
}

FString AArkCameraPawn::GetRegionActionLabel() const
{
    if (RegionWeight >= 0.5f) return TEXT("返回星系全景");
    return ActiveExtragalacticBody == EArkExtragalacticBody::X05_LMC ? TEXT("查看蜘蛛星云") : TEXT("查看双核");
}

void AArkCameraPawn::ToggleRegionView()
{
    if (!HasRegionView()) return;
    LegacyRegionDistance = 0.0f;
    const bool bLmc = ActiveExtragalacticBody == EArkExtragalacticBody::X05_LMC;
    TargetOrbitDistance = RegionWeight >= 0.5f ? InitialView.OrbitDistance :
        CurrentBodyOrbitRadiusCm * (bLmc ? 0.95f : 1.55f);
    TargetOrbitYaw = InitialView.OrbitYaw;
    TargetOrbitPitch = InitialView.OrbitPitch;
    SetFocalLengthMm(InitialView.FocalLengthMm);
}

bool AArkCameraPawn::BuildStellarLayer(const FString& Code, const FVector& Center, const FQuat& Rotation)
{
    if (StellarLayer)
    {
        StellarLayer->SetVisibility(false);
        StellarLayer->ClearAllMeshSections();
    }
    TArray<uint8> Raw;
    if (!ReadStars(Code, Raw)) return false;
    const int32 WideCount = Raw.Num() / sizeof(FArkStarPoint);
    UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Voyage/Extragalactic/Materials/M_StellarLight.M_StellarLight"));
    if (RegionVolume)
    {
        TArray<uint8> Detail;
        if (ReadStars(Code + TEXT("Detail"), Detail)) Raw.Append(Detail);
        UMaterialInterface* RegionLight = LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/Voyage/Extragalactic/Materials/M_RegionStars.M_RegionStars"));
        if (!RegionLight) return false;
        RegionStars = UMaterialInstanceDynamic::Create(RegionLight, this);
        Material = RegionStars;
    }
    if (!Material) return false;
    if (!StellarLayer)
    {
        StellarLayer = NewObject<UProceduralMeshComponent>(this);
        StellarLayer->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        StellarLayer->SetCastShadow(false);
        StellarLayer->SetCanEverAffectNavigation(false);
        StellarLayer->SetTranslucentSortPriority(2);
        StellarLayer->SetBoundsScale(1.25f);
        StellarLayer->RegisterComponent();
    }
    // 每次切换只生成当前目标的一批几何，位置保持在世界空间，镜头移动不重建。
    StellarLayer->SetWorldLocationAndRotation(Center, Rotation);
    const int32 Count = Raw.Num() / sizeof(FArkStarPoint);
    TArray<FVector> Points;
    TArray<FVector2D> UV;
    TArray<FVector2D> Sizes;
    TArray<FColor> Colors;
    TArray<int32> Indices;
    Points.Reserve(Count * 4);
    UV.Reserve(Count * 4);
    Sizes.Reserve(Count * 4);
    Colors.Reserve(Count * 4);
    Indices.Reserve(Count * 6);
    const FVector2D Corners[] = {{0,0}, {1,0}, {1,1}, {0,1}};
    const bool bCluster = Code == TEXT("G07");
    for (int32 Index = 0; Index < Count; ++Index)
    {
        FArkStarPoint Point;
        FMemory::Memcpy(&Point, Raw.GetData() + Index * sizeof(Point), sizeof(Point));
        const bool bLocal = Index >= WideCount;
        const FVector Normalized = bLocal ? RegionOffset + FVector(Point.Position) * RegionScale : FVector(Point.Position);
        const FVector Location = Normalized * CurrentBodyOrbitRadiusCm;
        const float Mag = Point.Magnitude / 255.0f;
        // 球状星团只有离散恒星，中心的光度随半径衰减，外层保留暗星。
        const float Core = bCluster ? FMath::Exp(-Point.Position.SizeSquared() / 0.0625f) : 0.0f;
        const float Size = bCluster ? 0.76f + Mag * 1.35f + Core * 0.47f : 0.49f + Mag * 1.5f;
        const float Gain = bCluster ? 0.58f + Mag * 2.7f + Core * 3.6f : 0.32f + Mag * 1.8f;
        for (const FVector2D& Corner : Corners)
        {
            Points.Add(Location + FVector(Corner.X, 0, Corner.Y));
            UV.Add(Corner);
            // 亮度符号标记所属视场，同一批网格可随体积同步淡入淡出。
            Sizes.Emplace(Size, bLocal ? -Gain : Gain);
            Colors.Emplace(Point.Red, Point.Green, Point.Blue, 255);
        }
        const int32 V = Index * 4;
        Indices.Append({V, V+1, V+2, V, V+2, V+3});
    }
    StellarLayer->SetMaterial(0, Material);
    StellarLayer->CreateMeshSection(0, Points, Indices, {}, UV, Sizes, {}, {}, Colors, {}, false);
    StellarLayer->SetVisibility(true);
    return true;
}
