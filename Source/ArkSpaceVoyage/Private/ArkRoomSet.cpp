#include "ArkRoomSet.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
    using ArkRooms::EDeck;
    constexpr int32 RackCount = 6;
    constexpr int32 AgeCount = 3;
    constexpr double LoadTimeout = 12.0;
    constexpr double DoorTravel = 1.39;

    struct FModule
    {
        EDeck Deck;
        const TCHAR* Name;
        double X;
        double Y;
        double Z;
        bool bCoated;
        bool bMotor;
    };

    constexpr FModule CabinModules[] = {
#include "ArkRoomLayout.inl"
    };

    FSoftObjectPath Model(const TCHAR* Name)
    {
        return FSoftObjectPath(FString::Printf(TEXT("/Game/Voyage/Interior/CabinRooms/SM_CR_%s.SM_CR_%s"), Name, Name));
    }

    FSoftObjectPath Plant(int32 Age)
    {
        const TCHAR* Names[] = {TEXT("Sprout"), TEXT("Leaf"), TEXT("Heart")};
        return FSoftObjectPath(FString::Printf(TEXT("/Game/Voyage/Interior/Hydroponics/SM_Hydro%s.SM_Hydro%s"),
            Names[Age], Names[Age]));
    }

    void Mount(AActor& Stage, UStaticMeshComponent& Part, UStaticMesh* Mesh, bool bMotor, UMaterialInterface* Skin)
    {
        Part.SetMobility(bMotor ? EComponentMobility::Movable : EComponentMobility::Static);
        Part.SetupAttachment(Stage.GetRootComponent());
        Part.SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part.SetGenerateOverlapEvents(false);
        Part.SetCastShadow(false);
        Part.SetCanEverAffectNavigation(false);
        Part.SetStaticMesh(Mesh);
        if (Skin) Part.SetMaterial(0, Skin);
    }

    void Cluster(AActor& Stage, UStaticMesh* Mesh, UMaterialInterface* Skin, const TArray<FTransform>& Poses)
    {
        auto* Group = NewObject<UHierarchicalInstancedStaticMeshComponent>(&Stage);
        Mount(Stage, *Group, Mesh, false, Skin);
        Group->AddInstances(Poses, false, false, false);
        Group->RegisterComponent();
    }

    void Grow(AActor& Stage, const TArray<FTransform>& Racks)
    {
        // 以架体局部坐标生成三种生长期，单架 3 层、每层 2 行 5 杯。结构在建模清单逐株核过。
        TArray<FTransform> ByAge[AgeCount];
        for (int32 Row = 0; Row < Racks.Num(); ++Row)
        {
            for (int32 Cell = 0; Cell < 30; ++Cell)
            {
                const int32 Tier = Cell / 10;
                const int32 Side = Cell % 10 < 5 ? -1 : 1;
                const int32 Column = Cell % 5;
                const int32 Index = Row * 30 + Cell;
                int32 Age = 0;
                if (Tier == 0) Age = (Column + Row) % 3 == 0 ? 1 : 2;
                if (Tier == 1) Age = (Column + Row + Side) % 3 == 0 ? 2 : 1;
                const double Scale = .90 + .045 * ((Index + 3) % 6) + (Age == 0 ? .09 : 0);
                const FVector P = Racks[Row].GetLocation() + FVector(48.0 * (Column - 2), 22.0 * Side, 73.3 + 84.0 * Tier);
                ByAge[Age].Emplace(FRotator(0, (Index * 137 + Row * 23) % 360, 0), P, FVector(Scale));
            }
        }
        for (int32 I = 0; I < AgeCount; ++I)
        {
            Cluster(Stage, CastChecked<UStaticMesh>(Plant(I).ResolveObject()), nullptr, ByAge[I]);
        }
        UE_LOG(LogTemp, Display, TEXT("生态室装配完成，水培架 %d，实体叶菜 %d，三组植株各有三级细节"),
            Racks.Num(), ByAge[0].Num() + ByAge[1].Num() + ByAge[2].Num());
    }

    void AddBlock(TArray<FBox2D>& Out, double X1, double Y1, double X2, double Y2)
    {
        Out.Add(FBox2D(FVector2D(X1,Y1), FVector2D(X2,Y2)).ExpandBy(.25));
    }

    void BlockEquipment(EDeck Deck, TArray<FBox2D>& Out)
    {
        if (Deck == EDeck::Annex)
        {
            AddBlock(Out, -2.55, 4.26, -.48, 4.99);
            return;
        }
        if (Deck == EDeck::Vista)
        {
            AddBlock(Out, 1.024, -1.68, 2.076, -.168);
            AddBlock(Out, -.38, 1.916, 1.468, 2.928);
            return;
        }
        AddBlock(Out, 1.46, -1.868, 2.636, .127);
        switch (Deck)
        {
        case EDeck::Suit:
        case EDeck::Med:
            AddBlock(Out, .19, 1.33, 2.16, 3.14);
            if (Deck == EDeck::Med) AddBlock(Out, -.24, -1.65, 2.07, -.09);
            break;
        case EDeck::Gym:
            AddBlock(Out, .29, -2.79, 1.36, -.776);
            AddBlock(Out, .04, -.642, 1.33, -.022);
            AddBlock(Out, .083, 1.572, 2.109, 3.11);
            break;
        case EDeck::Command:
            AddBlock(Out, -.051, -1.689, 1.627, .164);
            AddBlock(Out, -.236, 1.109, 2.174, 3.12);
            break;
        default:
            break;
        }
    }
}

bool ArkRooms::Fitted(EDeck Deck)
{
    return Deck >= EDeck::Annex && Deck <= EDeck::Vista;
}

const TCHAR* ArkRooms::Title(EDeck Deck)
{
    switch (Deck)
    {
    case EDeck::Suit: return TEXT("机甲实验室");
    case EDeck::Med: return TEXT("医疗室");
    case EDeck::Gym: return TEXT("健身房");
    case EDeck::Command: return TEXT("作战指挥室");
    case EDeck::Annex: return TEXT("生态区");
    case EDeck::Vista: return TEXT("悬海观测室");
    default: return TEXT("悬海城");
    }
}

bool ArkRooms::CanStep(EDeck Deck, double X, double Y)
{
    // 观测室前墙向两边收成斜窗。贴近扶手时仍留出视点和肩宽。
    if (Deck == EDeck::Vista && (X > 1.93 || X + 1.138*FMath::Abs(Y) > 4.045)) return false;
    // 储物柜、窗台和门套分别留出肩宽。设备碰撞另由装配表限制。
    return X >= -2.262 && X <= 2.01 && Y >= -2.45 && Y <= 2.78;
}

void FArkRoomSet::SetDay(float Day)
{
    // 舷窗与水培区天窗共用同一份动态材质，随悬海城昼夜变化。设备屏幕和近地轨道保持自发光。
    for (UMaterialInstanceDynamic* Layer : {Finish, Sea, Planter, Armor})
    {
        if (Layer) Layer->SetScalarParameterValue(TEXT("Cycle"), Day);
    }
}

void FArkRoomSet::Toggle()
{
    bRunning = !bRunning;
}

void FArkRoomSet::Animate(ArkRooms::EDeck Deck, float Dt, float Door)
{
    if (!Finish) return;
    if (Deck == EDeck::Annex)
    {
        if (LastOpen == Door) return;
        LastOpen = Door;
        const double At = 100.0 * (.676 + DoorTravel * FMath::SmoothStep(0.f, .99f, Door));
        Left->SetRelativeLocation(FVector(0, -At, 0));
        Right->SetRelativeLocation(FVector(0, At, 0));
        Finish->SetScalarParameterValue(TEXT("Opened"), Door);
        return;
    }
    if (!Device) return;
    if (Deck == EDeck::Suit)
    {
        if (bRunning && !Stand.Active()) Clock += Dt;
        Stand.Advance(*Device, 125.6 + FMath::Sin(Clock * 1.33) * 79.0, Dt);
        return;
    }
    if (!bRunning) return;
    Clock += Dt;
    if (Deck == EDeck::Command)
    {
        Device->SetRelativeRotation(FRotator(0, Clock * 9.0, 0));
    }
    else if (Deck == EDeck::Gym)
    {
        // 以防滑条的物理间距循环，首尾都藏进滚筒罩。
        constexpr double Pitch = 5.8 * .946;
        Device->SetRelativeLocation(FVector(0, FMath::Fmod(Clock * 48.0, Pitch), 0));
    }
    else if (Deck == EDeck::Med)
    {
        // 限位在护栏与枕端固定件之间，侧架跟随扫描拱同步移动。
        Device->SetRelativeLocation(FVector(113.2 + FMath::Sin(Clock * .87) * 35.2, -86.9, 0));
    }
    else if (Deck == EDeck::Vista)
    {
        // 两端在窗框外自然减速折返，昼夜切换不重置车位。
        Device->SetRelativeLocation(FVector(664., 928. * FMath::Sin(Clock * .197), 48.5));
    }
}

void FArkRoomLoad::Reset()
{
    if (Pending && !Pending->HasLoadCompleted()) Pending->CancelHandle();
    Pending.Reset();
    Paths.Reset();
}

void FArkRoomLoad::List(ArkRooms::EDeck Deck)
{
    Reset();
    Target = Deck;
    RequestedAt = FPlatformTime::Seconds();
    for (const FModule& Part : CabinModules)
    {
        if (Part.Deck == Deck) Paths.AddUnique(Model(Part.Name));
    }
    if (Deck == ArkRooms::EDeck::Annex)
    {
        for (int32 I = 0; I < AgeCount; ++I) Paths.Add(Plant(I));
    }
}

bool FArkRoomLoad::Start(ArkRooms::EDeck Deck)
{
    List(Deck);
    if (Paths.IsEmpty()) return false;
    Pending = UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths);
    return Pending.IsValid();
}

bool FArkRoomLoad::Waiting() const
{
    return Pending && !Pending->HasLoadCompleted() && !Pending->WasCanceled()
        && FPlatformTime::Seconds() - RequestedAt < LoadTimeout;
}

bool FArkRoomLoad::Ready() const
{
    if (!Pending || !Pending->HasLoadCompleted() || Pending->WasCanceled()) return false;
    for (const FSoftObjectPath& Path : Paths)
    {
        auto* Mesh = Cast<UStaticMesh>(Path.ResolveObject());
        if (!IsValid(Mesh) || !Mesh->GetMaterial(0)) return false;
        if (Mesh->GetName().StartsWith(TEXT("SM_Hydro")) && Mesh->GetNumLODs() != 3) return false;
    }
    return true;
}

bool FArkRoomLoad::Attach(AActor& Stage, FArkRoomSet& Parts, TArray<FBox2D>& Blocks)
{
    check(IsInGameThread());
    if (!Ready()) return false;
    const double Begin = FPlatformTime::Seconds();
    TArray<FTransform> Racks;
    TArray<FTransform> Desks;
    for (const FModule& Piece : CabinModules)
    {
        if (Piece.Deck != Target) continue;
        auto* Mesh = CastChecked<UStaticMesh>(Model(Piece.Name).ResolveObject());
        if (!Parts.Finish && Piece.bCoated)
        {
            Parts.Finish = UMaterialInstanceDynamic::Create(Mesh->GetMaterial(0), &Stage);
            if (!Parts.Finish) return false;
            Parts.Finish->SetScalarParameterValue(TEXT("Night"), Target == EDeck::Command ? 1.f : 0.f);
            Parts.Finish->SetScalarParameterValue(TEXT("Greenhouse"), Target == EDeck::Annex ? 1.f : 0.f);
        }
        const FVector Pos(Piece.X, Piece.Y, Piece.Z);
        const FName Kind(Piece.Name);
        if (Kind == TEXT("Rack") || Kind == TEXT("Desk"))
        {
            const bool bRack = Kind == TEXT("Rack");
            (bRack ? Racks : Desks).Emplace(Pos * 100.);
            const double DX = bRack ? 1.38 : 1.175;
            const double DY = bRack ? .56 : 1.35;
            AddBlock(Blocks, Pos.X - DX, Pos.Y - DY, Pos.X + DX, Pos.Y + DY);
            continue;
        }
        UMaterialInstanceDynamic* Skin = Piece.bCoated ? Parts.Finish : nullptr;
        const bool bSea = Kind == TEXT("Sea") || Kind == TEXT("Water") || Kind == TEXT("Bay");
        if (bSea || Kind == TEXT("Pot") || Kind == TEXT("Rig"))
        {
            UMaterialInstanceDynamic*& Layer = bSea ? Parts.Sea : (Kind == TEXT("Rig") ? Parts.Armor : Parts.Planter);
            if (!Layer) Layer = UMaterialInstanceDynamic::Create(Mesh->GetMaterial(0), &Stage);
            if (!Layer) return false;
            Skin = Layer;
        }
        auto* Part = NewObject<UStaticMeshComponent>(&Stage);
        Mount(Stage, *Part, Mesh, Piece.bMotor, Skin);
        Part->SetRelativeLocation(100. * Pos);
        Part->RegisterComponent();
        if (Piece.bMotor)
        {
            if (Kind == TEXT("GateL")) Parts.Left = Part;
            else if (Kind == TEXT("GateR")) Parts.Right = Part;
            else if (Kind == TEXT("Turntable")) Parts.Stand.Base = Part;
            else if (Kind == TEXT("Rig"))
            {
                Parts.Stand.Body = Part;
                Parts.Stand.Home = Pos * 100.;
            }
            else Parts.Device = Part;
        }
    }
    if (Target == EDeck::Suit && (!Parts.Stand.Body || !Parts.Stand.Base || !Parts.Device)) return false;
    if (Target == EDeck::Annex)
    {
        if (Racks.Num() != RackCount || Desks.Num() != 2 || !Parts.Left || !Parts.Right) return false;
        Cluster(Stage, CastChecked<UStaticMesh>(Model(TEXT("Rack")).ResolveObject()), Parts.Finish, Racks);
        Cluster(Stage, CastChecked<UStaticMesh>(Model(TEXT("Desk")).ResolveObject()), Parts.Finish, Desks);
        Grow(Stage, Racks);
    }
    BlockEquipment(Target, Blocks);
    Parts.Animate(Target, 0.f, 0.f);
    UE_LOG(LogTemp, Display, TEXT("舱室装配 %s，引用网格 %d，等待 %.2f 毫秒，装配 %.2f 毫秒"),
        ArkRooms::Title(Target), Paths.Num(), (Begin - RequestedAt) * 1000, (FPlatformTime::Seconds() - Begin) * 1000);
    Reset();
    return Parts.Finish != nullptr;
}

#if WITH_EDITOR
bool FArkRoomLoad::Preview(AActor& Stage, ArkRooms::EDeck Deck, FArkRoomSet& Parts)
{
    List(Deck);
    Pending = UAssetManager::GetStreamableManager().RequestSyncLoad(Paths);
    TArray<FBox2D> Blocks;
    return Attach(Stage, Parts, Blocks);
}
#endif
