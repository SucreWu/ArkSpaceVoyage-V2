#include "ArkHydroCell.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RHIStats.h"

namespace
{
    TAutoConsoleVariable<int32> Pilot(TEXT("ark.Interior.HydroPilot"), 1,
        TEXT("D08 生态室，0 使用原水培和舷窗，1 使用首架中格样板和低反射舷窗，重新登舰后生效。"));

    constexpr const TCHAR* HorizonPath = TEXT("/Game/Voyage/Interior/Hydroponics/M_D08Horizon.M_D08Horizon");
    constexpr double LoadLimit = 3.0;
    constexpr int32 Rack = 3;
    constexpr int32 LodCount = 3;
    const TCHAR* const Assets[] =
    {
        TEXT("/Game/Voyage/Interior/Hydroponics/SM_HydroSprout.SM_HydroSprout"),
        TEXT("/Game/Voyage/Interior/Hydroponics/SM_HydroLeaf.SM_HydroLeaf"),
        TEXT("/Game/Voyage/Interior/Hydroponics/SM_HydroHeart.SM_HydroHeart"),
        TEXT("/Game/Voyage/Interior/Hydroponics/SM_HydroTray.SM_HydroTray")
    };

    struct FPlant
    {
        double X, Y, Z;
        int32 Growth;
        double Yaw, Scale;
    };

    constexpr FPlant Plants[] =
    {
#include "ArkHydroLayout.inl"
    };

    void Prepare(UStaticMeshComponent& Part, AActor& Stage, UStaticMesh* Asset, UMaterialInstanceDynamic* Skin)
    {
        Part.SetMobility(EComponentMobility::Static);
        Part.SetupAttachment(Stage.GetRootComponent());
        Part.SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part.SetGenerateOverlapEvents(false);
        Part.SetCanEverAffectNavigation(false);
        Part.SetCastShadow(false);
        Part.SetStaticMesh(Asset);
        Part.SetMaterial(0, Skin);
        Part.SetRelativeLocation(100.0 * FVector(ArkHydro::CenterX, ArkHydro::CenterY, ArkHydro::Height(ArkHydro::Level)));
    }

    UMaterialInstanceDynamic* Install(AActor& Stage)
    {
        UStaticMesh* Bodies[UE_ARRAY_COUNT(Assets)] = {};
        for (int32 Index = 0; Index < static_cast<int32>(UE_ARRAY_COUNT(Assets)); ++Index)
        {
            UStaticMesh* Mesh = Cast<UStaticMesh>(FSoftObjectPath(Assets[Index]).ResolveObject());
            if (!IsValid(Mesh) || Mesh->GetNumLODs() != LodCount || !Mesh->GetMaterial(0)
                || (Index > 0 && Mesh->GetMaterial(0) != Bodies[0]->GetMaterial(0)))
            {
                UE_LOG(LogTemp, Warning, TEXT("水培件校验失败 %s"), Assets[Index]);
                return nullptr;
            }
            Bodies[Index] = Mesh;
        }
        UMaterialInstanceDynamic* Skin = UMaterialInstanceDynamic::Create(Bodies[Rack]->GetMaterial(0), &Stage);
        if (!Skin) return nullptr;
        UStaticMeshComponent* Pan = NewObject<UStaticMeshComponent>(&Stage, TEXT("HydroTray"));
        Prepare(*Pan, Stage, Bodies[Rack], Skin);
        Pan->RegisterComponent();
        int32 Stems = 0;
        for (int32 Age = 0; Age < Rack; ++Age)
        {
            TArray<FTransform> Instances;
            for (const FPlant& Plant : Plants)
            {
                if (Plant.Growth != Age) continue;
                Instances.Emplace(FRotator(0, Plant.Yaw, 0), 100.0 * FVector(Plant.X, Plant.Y, Plant.Z), FVector(Plant.Scale));
            }
            if (Instances.IsEmpty()) continue;
            auto* Cluster = NewObject<UHierarchicalInstancedStaticMeshComponent>(&Stage);
            Prepare(*Cluster, Stage, Bodies[Age], Skin);
            Cluster->AddInstances(Instances, false, false, false);
            Cluster->RegisterComponent();
            Stems += Cluster->GetInstanceCount();
        }
        UE_LOG(LogTemp, Display, TEXT("水培样板就绪，杯位 %d，实体苗 %d，实例组 %d，槽体 1，材质 1"),
            static_cast<int32>(UE_ARRAY_COUNT(Plants)), Stems, Rack);
        return Skin;
    }
}

bool FArkHydroLoad::Start()
{
    if (Pilot.GetValueOnGameThread() != 1) return false;
    TArray<FSoftObjectPath> Paths;
    for (const TCHAR* Path : Assets) Paths.Emplace(Path);
    Paths.Emplace(HorizonPath);
    RequestedAt = FPlatformTime::Seconds();
    Pending = UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Paths));
    return Pending.IsValid();
}

bool FArkHydroLoad::Waiting() const
{
    return Pending && !Pending->HasLoadCompleted() && !Pending->WasCanceled()
        && FPlatformTime::Seconds() - RequestedAt < LoadLimit;
}

UMaterialInstanceDynamic* FArkHydroLoad::Attach(AActor* Stage, UProceduralMeshComponent& Shell)
{
    check(IsInGameThread());
    const double Begin = FPlatformTime::Seconds();
    UMaterialInstanceDynamic* Skin = nullptr;
    if (Pending && Pending->HasLoadCompleted() && !Pending->WasCanceled())
    {
        auto* Sky = Cast<UMaterialInterface>(FSoftObjectPath(HorizonPath).ResolveObject());
        if (IsValid(Sky))
        {
            Skin = Install(*Stage);
            if (Skin) ArkHydro::AddHorizon(Shell, *Sky);
        }
        else
        {
            UE_LOG(LogTemp, Warning, TEXT("舷窗行星读取失败，恢复简版"));
        }
    }
    if (!Skin)
    {
        if (Pending && !Pending->HasLoadCompleted()) Pending->CancelHandle();
        UE_LOG(LogTemp, Warning, TEXT("D08 样板资源未就绪，保留同格原水培"));
    }
    Pending.Reset();
    UE_LOG(LogTemp, Display, TEXT("水培异步请求至装配前 %.2f 毫秒，主线程装配 %.2f 毫秒"),
        (Begin-RequestedAt)*1000.0, (FPlatformTime::Seconds()-Begin)*1000.0);
    return Skin;
}

void ArkHydro::Sample(const FVector& Feet, const FRotator& Look, bool bInstalled)
{
#if !UE_BUILD_SHIPPING
    static const bool bCapture = FParse::Param(FCommandLine::Get(), TEXT("ArkHydroStats"));
    if (bCapture && GFrameCounter % 5 == 0)
    {
        UE_LOG(LogTemp, Display, TEXT("水培统计 样板=%d 坐标=%.3f/%.3f/%.3f 朝向=%.2f/%.2f 绘制=%d 图元=%d"),
            bInstalled ? 1 : 0, Feet.X, Feet.Y, Feet.Z, Look.Yaw, Look.Pitch,
            GNumDrawCallsRHI[0], GNumPrimitivesDrawnRHI[0]);
    }
#endif
}

