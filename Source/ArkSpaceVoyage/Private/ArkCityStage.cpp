#include "ArkCityStage.h"
#include "ArkInterior.h"
#include "ArkCabinAlbum.h"

#include "ArkCrewPose.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include <type_traits>

namespace ArkCityScene
{
    constexpr float SampleRate = 24.f;
    constexpr int32 FrameCount = 288;
    constexpr float LastFrame = FrameCount-1;
    constexpr float DoorSeconds = 1.1f;
    const FName Bag(TEXT("Bag")), Train(TEXT("Train")), Car(TEXT("Car"));
    const FName LowerS(TEXT("LiftDoor_G_S")), LowerN(TEXT("LiftDoor_G_N"));
    const FName UpperS(TEXT("LiftDoor_U_S")), UpperN(TEXT("LiftDoor_U_N"));
    const FName SlideA(TEXT("Slide_A")), SlideB(TEXT("Slide_B"));
    const TSet<FName> MovingParts = {Bag, Train, Car, LowerS, LowerN, UpperS, UpperN, SlideA, SlideB};
    const TSet<FString> Shadowless = {
        TEXT("Wave"), TEXT("Ocean"), TEXT("Lip"), TEXT("Shoal"), TEXT("Shafts"),
        TEXT("Hull"), TEXT("Beyond"), TEXT("Porthole"), TEXT("Turn")
    };
    const FName Ocean(TEXT("M_CT_Ocean")), Lip(TEXT("M_FX_Lip")), Foliage(TEXT("M_Foliage"));
    const FName Wall(TEXT("M_CT_Wall")), Paving(TEXT("M_CT_Paving"));
    const FName Glass(TEXT("M_Glass")), SideGlass(TEXT("M_CT_GlassSide"));
    const FName Apartments(TEXT("M_CT_Apartments")), Shafts(TEXT("M_FX_Shafts"));
    // 原网格继续使用签收时的材质槽。只为这三个自发光通道提供可调的同源材质。
    const TMap<FName, const TCHAR*> TintMaterials = {
        {Ocean,TEXT("/Game/Voyage/Interior/SuspendedCity/Mood/M_NT_Ocean.M_NT_Ocean")},
        {Shafts,TEXT("/Game/Voyage/Interior/SuspendedCity/Mood/M_NT_Shafts.M_NT_Shafts")},
        {Apartments,TEXT("/Game/Voyage/Interior/SuspendedCity/Mood/M_NT_Apartments.M_NT_Apartments")}
    };
    const TSet<FName> LiveMaterials = {
        Ocean, Lip, Foliage, Wall, Paving, Glass, SideGlass, Shafts, Apartments, FName(TEXT("M_FX_Shoal"))
    };

    template <typename T>
    T* Load(const FJsonObject& Item, const TCHAR* Key)
    {
        FString Asset;
        if (!Item.TryGetStringField(Key,Asset) || !Asset.StartsWith(TEXT("/Game/Voyage/Interior/SuspendedCity/"))) return nullptr;
        return LoadObject<T>(nullptr,*Asset);
    }

    using FRows = TArray<TSharedPtr<FJsonValue>>;
    template <typename T>
    bool ReadTuple(const FJsonObject& Item, const TCHAR* Key, T& Out, int32 Size=3)
    {
        const FRows* Values = nullptr;
        if (!Item.TryGetArrayField(Key,Values) || Values->Num()!=Size) return false;
        for (int32 I=0; I<Size; ++I)
        {
            double Value = 0;
            if (!(*Values)[I]->TryGetNumber(Value) || !FMath::IsFinite(Value)) return false;
            auto& Channel = Out.Component(I);
            Channel = static_cast<std::remove_reference_t<decltype(Channel)>>(Value);
        }
        return true;
    }

    // 个人舱的三幅竖框已有外沿和锁扣。用共用衬板盖住原纸样，横向原片按原比例居中。
    bool AddAlbum(AActor* Stage,TArray<UMaterialInstanceDynamic*>& Frames)
    {
        UMaterialInterface* Deck = LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Voyage/Interior/M_Deck.M_Deck"));
        if (!Deck) return false;
        UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(Stage);
        Mesh->SetupAttachment(Stage->GetRootComponent());
        Mesh->ComponentTags.Add(TEXT("CabinAlbum"));
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCastShadow(false);
        FArkRoom Mat;
        const uint32 Graphite = Mat.Glow(0x263d43,.52f);
        for (const double Along : {19.180,19.989,20.798})
        {
            const FVector Center = ArkCityRoute::Deck(-25.974,Along,1.627);
            const FVector X(.286,0.,0.);
            const FVector Z(0.,0.,.389);
            Mat.Quad(Center-X+Z,Center+X+Z,Center+X-Z,Center-X-Z,Graphite);
            if (!FArkCabinAlbum::AddFrame(Mesh,Frames,Center+FVector(0.,.006,0.),FVector::ForwardVector,.548)) return false;
        }
        const int32 Back = Mesh->GetNumSections();
        const FArkPart& G = Mat.Parts[0];
        Mesh->CreateMeshSection(Back,G.Points,G.Indices,G.Normals,G.Light,G.Plan,G.Level,{},G.Paint,{},false);
        Mesh->SetMaterial(Back,Deck);
        Mesh->RegisterComponent();
        return Mesh->IsRegistered();
    }

    // 门楣与梯厢指路牌共用一张字表。六块板连同收边合成同一节，静止、不碰撞、不参与相框轮换。
    bool AddDirections(AActor* Stage)
    {
        UTexture2D* Atlas = LoadObject<UTexture2D>(nullptr,
            TEXT("/Game/Voyage/Interior/SuspendedCity/Signs/T_CityWayfinding.T_CityWayfinding"));
        UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/Voyage/Interior/M_CabinPhoto.M_CabinPhoto"));
        if (!Atlas || !Base) return false;

        TArray<FVector> Points;
        TArray<int32> Indices;
        TArray<FVector2D> UV;
        Points.Reserve(120);
        Indices.Reserve(180);
        UV.Reserve(120);
        // 每行依次为图集左上角、右下角。客梯内门的两块牌拼在最后一行。
        const FIntRect Regions[] = {
            {8,16,1016,184}, {8,216,1016,384}, {8,416,1016,584}, {8,616,1016,784},
            {8,850,608,950}, {624,818,1016,982}
        };
        const auto Quad = [&](FVector A, FVector B, FVector C, FVector D, int32 Row)
        {
            const int32 I = Points.Num();
            Points.Append({A,B,C,D});
            Indices.Append({I,I+1,I+2,I,I+2,I+3});
            // 板边只取图集底端的深色留白。正面避开相邻行的下采样渗色。
            const FIntRect Rect = Row<0 ? FIntRect(500,1008,524,1012) : Regions[Row];
            const FVector2D Min = FVector2D(Rect.Min) / 1024.;
            const FVector2D Max = FVector2D(Rect.Max) / 1024.;
            UV.Append({Min,FVector2D(Max.X,Min.Y),Max,FVector2D(Min.X,Max.Y)});
        };
        const auto Plate = [&](int32 Row, double Along, double Depth, double Elevation, double Width, double Rim)
        {
            const double Side = Depth>0. ? 1. : -1.;
            const FVector C = ArkCityRoute::Deck(Depth,Along,Elevation)*100.;
            const FVector R(-Side*Width*50.,0.,0.);
            const FVector Z(0.,0.,Width*50.*Regions[Row].Height()/Regions[Row].Width());
            const FVector Back(0.,Side*Rim*100.,0.);
            const FVector Face[] = {C-R+Z,C+R+Z,C+R-Z,C-R-Z};
            Quad(Face[0],Face[1],Face[2],Face[3],Row);
            for (int32 I=0; I<4; ++I)
            {
                const FVector& A = Face[I];
                const FVector& B = Face[(I+1)%4];
                Quad(B,A,A+Back,B+Back,-1);
            }
        };
        // 两侧门楣的原字面最外缘为 21.339 米，留出 33 毫米净距。实验室内门加装上牌覆盖旧舱号。
        Plate(0,ArkCityRoute::D08Y,21.306,3.423,3.03,.108);
        Plate(1,ArkCityRoute::SuitY,21.306,3.423,3.03,.108);
        // 住宅雨棚最外沿在 -21.054 米，牌面装在雨棚前唇，避免被檐口遮住。
        Plate(2,20.,-21.004,3.501,2.70,.184);
        Plate(3,ArkCityRoute::D08Y,25.562,1.075,2.10,.25);
        Plate(4,ArkCityRoute::SuitY,25.562,1.075,2.10,.25);
        Plate(5,ArkCityRoute::SuitY,25.552,1.794,2.15,.26);

        UProceduralMeshComponent* Signs = NewObject<UProceduralMeshComponent>(Stage);
        Signs->SetupAttachment(Stage->GetRootComponent());
        Signs->ComponentTags.Add(TEXT("CityDirections"));
        Signs->SetMobility(EComponentMobility::Static);
        Signs->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Signs->SetCanEverAffectNavigation(false);
        Signs->SetCastShadow(false);
        UMaterialInstanceDynamic* Ink = UMaterialInstanceDynamic::Create(Base,Signs);
        if (!Ink) return false;
        Ink->SetTextureParameterValue(TEXT("Image"),Atlas);
        Signs->CreateMeshSection(0,Points,Indices,{},UV,{},{},false);
        Signs->SetMaterial(0,Ink);
        Signs->RegisterComponent();
        return Signs->IsRegistered();
    }

    // 原井壁在两层之间正对玩家。标尺固定在井壁上，随车的两枚指针与眼高齐平。
    bool AddLiftGauge(AActor* Stage,UMeshComponent* Cabin)
    {
        UMaterialInterface* Deck = LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Voyage/Interior/M_Deck.M_Deck"));
        if (!Deck || !Cabin) return false;
        FArkRoom R;
        const uint32 Amber = R.Glow(0xffc574,1.18f);
        const uint32 White = R.Glow(0xd8eee8,.93f);
        const uint32 Steel = R.Glow(0x5d777d,.62f);
        const uint32 Slate = R.Glow(0x17313a,.70f);
        const auto At = [](double X,double Z,double Depth)
        {
            return ArkCityRoute::Deck(Depth,6.-X,Z);
        };
        const auto Panel = [&](double X,double Z,double W,double H,double Depth,uint32 Color)
        {
            R.Quad(At(X+W*.5,Z-H*.5,Depth),At(X-W*.5,Z-H*.5,Depth),
                   At(X-W*.5,Z+H*.5,Depth),At(X+W*.5,Z+H*.5,Depth),Color);
        };

        // 只用井壁和轿厢之间的净间隙，不侵占停靠层门洞。每格 25 厘米。
        Panel(0,10.5,2.90,14.84,-31.981,Slate);
        for (int Side : {-1,1})
        {
            Panel(Side*1.25,10.5,.055,14.84,-31.984,Steel);
            Panel(Side*.63,10.5,.014,14.84,-31.984,Steel);
        }
        constexpr int Masks[] = {63,6,91,79,102,109,125,7,127,111};
        for (int I=6; I<=65; ++I)
        {
            const double Z=1.62+.25*I;
            const bool bMajor=I%4==0;
            const double Width=bMajor ? .51 : (I%2==0 ? .23 : .12);
            for (int Side : {-1,1})
            {
                Panel(Side*(1.216-Width*.5),Z,Width,bMajor ? .034 : .018,-31.989,bMajor ? Amber : White);
            }
            if (!bMajor) continue;
            for (int Digit=0; Digit<2; ++Digit)
            {
                const int Mask=Masks[Digit ? (I/4)%10 : I/40];
                const double X=Digit ? .174 : -.174;
                const auto Stroke=[&](int Bit,double U,double V,bool bHorizontal)
                {
                    if (Mask & (1<<Bit)) Panel(X+U,Z+V,bHorizontal ? .201 : .041,bHorizontal ? .041 : .193,-31.990,White);
                };
                Stroke(0,0,.246,true);
                Stroke(1,.119,.123,false);
                Stroke(2,.119,-.123,false);
                Stroke(3,0,-.246,true);
                Stroke(4,-.119,-.123,false);
                Stroke(5,-.119,.123,false);
                Stroke(6,0,0,true);
            }
        }
        R.BeginMotion(FVector::ZeroVector,FRotator::ZeroRotator);
        for (int Side : {-1,1})
        {
            Panel(Side*1.61,1.52,.32,3.,-32.043,Steel);
            Panel(Side*1.61,1.52,.261,3.,-32.052,Slate);
            Panel(Side*1.501,1.62,.023,1.74,-32.059,White);
            Panel(Side*1.58,1.62,.213,.048,-32.066,Amber);
            R.Tri(At(Side*1.315,1.62,-32.067),At(Side*1.48,1.62+.093*Side,-32.067),
                  At(Side*1.48,1.62-.093*Side,-32.067),Amber);
        }
        for (int I=0; I<R.Parts.Num(); ++I)
        {
            const FArkPart& G=R.Parts[I];
            UProceduralMeshComponent* PanelMesh=NewObject<UProceduralMeshComponent>(Stage);
            PanelMesh->SetupAttachment(I ? Cabin : Stage->GetRootComponent());
            PanelMesh->ComponentTags.Add(I ? TEXT("LiftIndex") : TEXT("LiftScale"));
            PanelMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            PanelMesh->SetCanEverAffectNavigation(false);
            PanelMesh->SetCastShadow(false);
            PanelMesh->CreateMeshSection(0,G.Points,G.Indices,G.Normals,G.Light,G.Plan,G.Level,{},G.Paint,{},false);
            PanelMesh->SetMaterial(0,Deck);
            PanelMesh->RegisterComponent();
            if (!PanelMesh->IsRegistered()) return false;
        }
        return true;
    }
}

void FArkCityStage::FTrack::Offset(const FVector& Value) const
{
    if (UMeshComponent* Item = Mesh.Get()) Item->SetRelativeLocation(Origin+Value);
}

bool FArkCityStage::Build(AActor* Stage,AActor* Viewer,TArray<UMaterialInstanceDynamic*>& Frames)
{
    using namespace ArkCityScene;
    check(IsInGameThread());
    const FString Path = FPaths::ProjectContentDir()/TEXT("Voyage/Interior/SuspendedCity/Plan/Scene.json");
    FString Data;
    TSharedPtr<FJsonObject> Plan;
    const FRows* Actors = nullptr;
    const FRows* Steps = nullptr;
    int32 Schema = 0;
    if (!FFileHelper::LoadFileToString(Data,*Path)
        || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Data),Plan) || !Plan
        || !Plan->TryGetNumberField(TEXT("version"),Schema) || Schema!=2
        || !Plan->TryGetArrayField(TEXT("actors"),Actors) || Actors->Num()!=55
        || !Plan->TryGetArrayField(TEXT("steps"),Steps) || Steps->Num()!=FrameCount)
    {
        UE_LOG(LogTemp,Error,TEXT("悬海城装配表缺失或版本不匹配"));
        return false;
    }
    Samples.Reserve(FrameCount);
    for (const auto& V : *Steps)
    {
        if (V->Type!=EJson::Object) return false;
        const FJsonObject& Row = *V->AsObject();
        FSample& S = Samples.AddDefaulted_GetRef();
        if (!ReadTuple(Row,TEXT("phase"),S.Phase,4) || !ReadTuple(Row,TEXT("bag"),S.Bag)
            || !ReadTuple(Row,TEXT("train"),S.Train) || !ReadTuple(Row,TEXT("lift"),S.Lift)) return false;
    }
    Stage->Tags.Add(TEXT("ArkSuspendedCity"));
    for (const auto& V : *Actors)
    {
        if (V->Type!=EJson::Object || !AddPiece(Stage,Viewer,*V->AsObject()))
        {
            UE_LOG(LogTemp,Error,TEXT("悬海城装配失败，停止启用当前舞台"));
            return false;
        }
    }
    if (People.Num()!=2 || Tracks.Num()!=MovingParts.Num() || Materials.Num()!=LiveMaterials.Num())
    {
        UE_LOG(LogTemp,Error,TEXT("悬海城装配不完整，人物 %d，动态部件 %d，动态材质 %d"),
            People.Num(),Tracks.Num(),Materials.Num());
        return false;
    }

    if (!AddLiftGauge(Stage,Tracks.FindChecked(Car).Mesh.Get()) || !AddAlbum(Stage,Frames)) return false;
    if (!AddDirections(Stage))
    {
        UE_LOG(LogTemp, Warning, TEXT("悬海城中文门牌未装配，保留原舱号与行走提示"));
    }
    UDirectionalLightComponent* Light = NewObject<UDirectionalLightComponent>(Stage,TEXT("CityDawn"));
    Light->SetupAttachment(Stage->GetRootComponent());
    Light->SetMobility(EComponentMobility::Movable);
    Light->SetRelativeRotation(FVector(-.28,.91,-1.).Rotation());
    Light->SetDynamicShadowDistanceMovableLight(5350.f);
    Light->SetDynamicShadowCascades(2);
    Light->SetCascadeDistributionExponent(2.f);
    Sun = Light;
    SetDay(1.f);
    Light->RegisterComponent();

    MoveScene(Motion);
    FVector Floor = FVector::ZeroVector;
    MoveLift(0.f,Floor);
    Tracks.FindChecked(SlideA).Offset(FVector(126.,0.,0.));
    Tracks.FindChecked(SlideB).Offset(FVector(253.,0.,0.));
    UE_LOG(LogTemp,Display,TEXT("悬海城已就绪，样段网格 %d，梯内标尺 2 件，个人舱相框 %d，蒙皮人物 %d，动态材质 %d，动作采样 %d，主线程 %d"),
        Actors->Num(),Frames.Num(),People.Num(),Materials.Num(),Samples.Num(),IsInGameThread());
    return true;
}

bool FArkCityStage::AddPiece(AActor* Stage,AActor* Viewer,const FJsonObject& Item)
{
    using namespace ArkCityScene;
    FString Id,Group;
    FVector At;
    double Yaw;
    if (!Item.TryGetStringField(TEXT("id"),Id) || !Item.TryGetStringField(TEXT("group"),Group)
        || !Item.TryGetNumberField(TEXT("yaw"),Yaw) || !ReadTuple(Item,TEXT("pos"),At)) return false;
    const FName Key(*Id);
    UMeshComponent* Piece;
    UPoseableMeshComponent* Person = nullptr;
    UArkCrewPose* Pose = nullptr;
    if (Group==TEXT("Actor"))
    {
        USkeletalMesh* Body = Load<USkeletalMesh>(Item,TEXT("mesh"));
        UMaterialInterface* Skin = Load<UMaterialInterface>(Item,TEXT("skin"));
        FString SourceHash;
        if (!Body || !Skin || !Body->GetSkeleton() || !Item.TryGetStringField(TEXT("motion"),SourceHash)) return false;
        Pose = Cast<UArkCrewPose>(Body->GetAssetUserDataOfClass(UArkCrewPose::StaticClass()));
        if (!Pose || !Pose->Matches(*Body,SourceHash,FrameCount,int32(SampleRate))) return false;
        Person = NewObject<UPoseableMeshComponent>(Stage);
        Person->SetSkinnedAssetAndUpdate(Body, true);
        Person->SetMaterial(0,Skin);
        Person->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        Piece = Person;
    }
    else
    {
        UStaticMesh* Body = Load<UStaticMesh>(Item,TEXT("mesh"));
        if (!Body) return false;
        UStaticMeshComponent* Comp = NewObject<UStaticMeshComponent>(Stage);
        Comp->SetMobility(MovingParts.Contains(Key) ? EComponentMobility::Movable : EComponentMobility::Static);
        Comp->SetStaticMesh(Body);
        Piece = Comp;
    }

    Piece->SetupAttachment(Stage->GetRootComponent());
    Piece->ComponentTags.Add(Key);
    if (Group==TEXT("Shafts")) Beams = Piece;
    Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Piece->SetGenerateOverlapEvents(false);
    Piece->SetCanEverAffectNavigation(false);
    Piece->SetRelativeLocationAndRotation(At,FRotator(0.,Yaw,0.));
    Piece->SetCastShadow(!Shadowless.Contains(Group));
    for (int32 I=0; I<Piece->GetNumMaterials(); ++I)
    {
        UMaterialInterface* Base = Piece->GetMaterial(I);
        if (!Base) return false;
        const FName Name = Base->GetFName();
        if (!LiveMaterials.Contains(Name)) continue;
        TWeakObjectPtr<UMaterialInstanceDynamic>& Shared = Materials.FindOrAdd(Name);
        if (!Shared.IsValid())
        {
            if (const auto* Asset = TintMaterials.Find(Name))
            {
                Base = LoadObject<UMaterialInterface>(nullptr,*Asset);
                if (!Base) return false;
            }
            UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base,Stage);
            if (!Mid) return false;
            if (Name==Paving || Name==Wall) Mid->SetScalarParameterValue(TEXT("Caus"),1.f);
            if (Name==Paving) Mid->SetScalarParameterValue(TEXT("NoPatrons"),0.f);
            if (Name==Foliage) Mid->SetScalarParameterValue(TEXT("Crown"),1.f);
            if (Name==Glass || Name==SideGlass) Mid->SetScalarParameterValue(TEXT("Pane"),1.f);
            Shared = Mid;
        }
        Piece->SetMaterial(I,Shared.Get());
    }
    Piece->RegisterComponent();
    if (Person)
    {
        if (Person->GetBoneSpaceTransforms().Num()!=Pose->Tracks.Num()) return false;
        Person->AddTickPrerequisiteActor(Viewer);
        People.Add(FPerson{Person,Pose});
    }
    if (MovingParts.Contains(Key)) Tracks.Add(Key,FTrack{Piece,At});
    return Piece->IsRegistered();
}

void FArkCityStage::SetActive(bool bActive)
{
    if (auto* Light = Sun.Get()) Light->SetVisibility(bActive);
    for (const auto& Person : People)
    {
        if (auto* Body = Person.Body.Get()) Body->SetComponentTickEnabled(bActive);
    }
}

void FArkCityStage::SetDay(float Day)
{
    using namespace ArkCityScene;
    if (AppliedDay==Day) return;
    AppliedDay = Day;
    // 保持清晨端点和方向不变。夜间收掉直射光与焦散，保留冷色水腹和住户窗光。
    const float T = FMath::SmoothStep(0.f,1.f,Day);
    if (auto* Light = Sun.Get())
    {
        Light->SetIntensity(FMath::Lerp(.57f,4.35f,T));
        Light->SetLightColor(FMath::Lerp(FLinearColor(.32f,.55f,1.f),FLinearColor(1.f,.79f,.56f),T));
    }
    if (auto* Beam = Beams.Get()) Beam->SetVisibility(T>0.f);
    const auto Tint = [&](FName Key,const FLinearColor& Night)
    {
        if (auto* Mat = Materials.FindChecked(Key).Get())
            Mat->SetVectorParameterValue(TEXT("DawnTint"),FMath::Lerp(Night,FLinearColor::White,T));
    };
    Tint(Ocean,FLinearColor(.13f,.31f,.63f));
    Tint(Shafts,FLinearColor::Black);
    Tint(Apartments,FLinearColor(1.17f,1.02f,.86f));
    for (FName Key : {Wall,Paving})
    {
        if (auto* Mat = Materials.FindChecked(Key).Get()) Mat->SetScalarParameterValue(TEXT("Caus"),T);
    }
    if (auto* Mat = Materials.FindChecked(Lip).Get()) Mat->SetScalarParameterValue(TEXT("Trans"),FMath::Lerp(.09f,1.f,T));
}

void FArkCityStage::MoveScene(float Frame)
{
    using namespace ArkCityScene;
    const int32 I = FMath::FloorToInt(Frame);
    const FSample& A = Samples[I];
    const int32 Next = FMath::Min(I+1,FrameCount-1);
    const FSample& B = Samples[Next];
    const float Alpha = Frame-I;
    const float Time = (Frame-51.f)/SampleRate;
    const FLinearColor Phase = FMath::Lerp(A.Phase,B.Phase,Alpha);
    for (const auto& Slot : Materials)
    {
        UMaterialInstanceDynamic* Mat = Slot.Value.Get();
        if (!Mat || Slot.Key==Glass || Slot.Key==SideGlass || Slot.Key==Apartments) continue;
        if (Slot.Key==Ocean || Slot.Key==Lip)
        {
            Mat->SetVectorParameterValue(TEXT("Phase"),Phase);
            Mat->SetScalarParameterValue(TEXT("PhaseLast"),Phase.A);
        }
        Mat->SetScalarParameterValue(Slot.Key==Foliage ? TEXT("Wind") : TEXT("Drift"), Time);
    }
    for (const auto& Person : People)
    {
        auto* Body = Person.Body.Get();
        const auto* Pose = Person.Pose.Get();
        if (Body && Pose) Pose->Apply(*Body,I,Next,Alpha);
    }
    Tracks.FindChecked(Bag).Offset(FMath::Lerp(A.Bag,B.Bag,Alpha));
    Tracks.FindChecked(Train).Offset(FMath::Lerp(A.Train,B.Train,Alpha));
}

void FArkCityStage::UpdateDoor(float Dt,const FVector& Feet)
{
    const bool bOpen = !bUpper && ArkCityRoute::NeedsDoor(Feet);
    const float Next = FMath::FInterpConstantTo(Door,bOpen ? 1.f : 0.f,Dt,1.f/ArkCityScene::DoorSeconds);
    if (Door==Next) return;
    Door = Next;
    const float Closed = 1.f-FMath::SmoothStep(0.f,1.f,Door);
    Tracks.FindChecked(ArkCityScene::SlideA).Offset(FVector(126.*Closed,0.,0.));
    Tracks.FindChecked(ArkCityScene::SlideB).Offset(FVector(253.*Closed,0.,0.));
}

void FArkCityStage::MoveLift(float Frame,FVector& Feet)
{
    using namespace ArkCityScene;
    const int32 I = FMath::FloorToInt(Frame);
    const FVector Pose = FMath::Lerp(Samples[I].Lift,Samples[FMath::Min(I+1,FrameCount-1)].Lift,Frame-I);
    Tracks.FindChecked(Car).Offset(FVector(0.,0.,Pose.X));
    Tracks.FindChecked(LowerS).Offset(FVector(Pose.Y,0.,0.));
    Tracks.FindChecked(LowerN).Offset(FVector(-Pose.Y,0.,0.));
    Tracks.FindChecked(UpperS).Offset(FVector(Pose.Z,0.,0.));
    Tracks.FindChecked(UpperN).Offset(FVector(-Pose.Z,0.,0.));
    Feet.Z = Pose.X*0.01;
}

void FArkCityStage::StartLift(const FVector& Feet,const FRotator& Look)
{
    if (Moving() || ArkCityRoute::Interaction(Feet,bUpper,Look)!=ArkCityRoute::EPort::Lift) return;
    Trip = 0.f;
    TripStart = Feet;
    TripView = Look;
    UE_LOG(LogTemp,Display,TEXT("观景梯启动，目标高度 %.0f 米"),bUpper ? 0. : ArkCityRoute::UpperZ);
}

void FArkCityStage::Advance(float Dt,FVector& Feet,FRotator& Look)
{
    using namespace ArkCityScene;
    Motion = FMath::Fmod(Motion+Dt*SampleRate,float(FrameCount));
    MoveScene(Motion);
    UpdateDoor(Dt,Feet);
    if (!Moving()) return;

    // 用同一行采样驱动轿厢和脚底。先站到厢内中心，转向出口，门完全打开后才切换可走层。
    Trip = FMath::Min(LastFrame,Trip+Dt*SampleRate);
    const float Stand = FMath::SmoothStep(0.f,SampleRate*1.4f,Trip);
    Feet = FMath::Lerp(TripStart,ArkCityRoute::Deck(-34.,6.),Stand);
    const double Turn = FMath::SmoothStep(0.f,SampleRate*2.8f,Trip);
    Look = FRotator(TripView.Pitch*(1.-Turn),TripView.Yaw+FMath::FindDeltaAngleDegrees(TripView.Yaw,90.)*Turn,0.).GetNormalized();
    MoveLift(bUpper ? LastFrame-Trip : Trip,Feet);
    if (Trip>=LastFrame)
    {
        bUpper = !bUpper;
        Trip = -1.f;
        UE_LOG(LogTemp,Display,TEXT("观景梯到站，脚底高度 %.3f 米，出口朝向 %.1f 度"),Feet.Z,Look.Yaw);
    }
}

bool FArkCityStage::CanStep(const FVector& Feet) const
{
    return !Moving() && ArkCityRoute::CanStand(Feet,bUpper,Door>=1.f);
}

FString FArkCityStage::Tip(const FVector& Feet, const FRotator& Look) const
{
    if (Moving()) return FString::Printf(TEXT("%s %.1f 米 · %s"),bUpper ? TEXT("下行") : TEXT("上行"),
        Feet.Z,bUpper ? TEXT("街面 0 米") : TEXT("高台 18 米"));
    switch (ArkCityRoute::Interaction(Feet, bUpper, Look))
    {
    case ArkCityRoute::EPort::Lobby:
        if (FMath::Abs(FMath::FindDeltaAngleDegrees(Look.Yaw, -90.)) < 55.)
            return TEXT("直走回广场 · 转身可再次乘梯");
        return FMath::FindDeltaAngleDegrees(Look.Yaw, 90.) > 0.
            ? TEXT("向右转，面向梯厢内侧乘梯") : TEXT("向左转，面向梯厢内侧乘梯");
    case ArkCityRoute::EPort::Lift: return bUpper ? TEXT("观景梯 · 返回街面") : TEXT("观景梯 · 上层看悬海与列车");
    case ArkCityRoute::EPort::Suit: return TEXT("机甲实验室 · 重型动力甲检修位");
    case ArkCityRoute::EPort::Annex: return TEXT("D08 生态区 · 值班室与独立生态室");
    default: break;
    }
    if (bUpper) return TEXT("沿护栏看右弯，原梯返回街面");
    if (ArkCityRoute::IsInside(Feet)) return TEXT("点击更换照片 · 原门返回悬海城");
    if (ArkCityRoute::NeedsDoor(Feet)) return Door<1.f ? TEXT("个人舱开门中") : TEXT("个人舱 · 可进入");
    const FVector2D P = ArkCityRoute::Plan(Feet);
    if (P.X < -20. && P.Y < 10.) return TEXT("走入观景梯后可上高台");
    if (P.X < -7. && P.Y>12.5 && P.Y<25.) return TEXT("早餐亭旁 · 金色 D07 门通往个人舱");
    if (P.X > 12.) return P.Y<17. ? TEXT("绿色 D08 · 经值班室去生态室") : TEXT("树庭后蓝色客梯 · 机甲实验室");
    return TEXT("左侧个人舱 · 右上舱室导航可直达各房间");
}
