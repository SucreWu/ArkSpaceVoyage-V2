#include "ArkCameraPawn.h"

#include "ArkSurveySubsystem.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/PointLight.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/DateTime.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

namespace
{
    constexpr float SensorWidthMm = 36.0f;
    constexpr float SafeNdcLimit = 0.85f;
    const float FocalPresets[] = { 18.0f, 28.0f, 42.0f, 65.0f, 105.0f, 200.0f };

    struct FArkHullSphere
    {
        FVector LocalOffsetCm;
        float RadiusCm;
    };

    const FArkHullSphere V7CrescentHullSpheres[] = {
        { FVector(     0.0f,  13800.0f,   0.0f), 5800.0f },
        { FVector(     0.0f,   8450.0f, 780.0f), 1150.0f },
        { FVector( -7600.0f,  13000.0f,   0.0f), 6000.0f },
        { FVector(  7600.0f,  13000.0f,   0.0f), 6000.0f },
        { FVector(-14600.0f,  10400.0f,   0.0f), 5800.0f },
        { FVector( 14600.0f,  10400.0f,   0.0f), 5800.0f },
        { FVector(-20500.0f,   5800.0f,   0.0f), 5000.0f },
        { FVector( 20500.0f,   5800.0f,   0.0f), 5000.0f },
        { FVector(-24500.0f,  -3200.0f,   0.0f), 4300.0f },
        { FVector( 24500.0f,  -3200.0f,   0.0f), 4300.0f },
        { FVector(-24200.0f, -13800.0f,   0.0f), 4100.0f },
        { FVector( 24200.0f, -13800.0f,   0.0f), 4100.0f },
    };

    constexpr float E04ShipAtmosMinAltitudeCm = 350000.0f;
    constexpr float E04ShipAtmosSoftBufferCm = 650000.0f;
    constexpr float E04CameraAtmosMinAltitudeCm = 110000.0f;
    constexpr float K09OuterSectorRadiusCm = 12000.0f;

    // P4 G04 猎户座中继链路有效距离（G04_Relay.json [1.0, 3.7] × 5.0 缩放 -> [500, 1850] cm）
    constexpr float G04MinLinkDistCm = 500.0f;
    constexpr float G04MaxLinkDistCm = 1850.0f;

    float FovFromFocalMm(float FocalMm)
    {
        const float Clamped = FMath::Clamp(FocalMm, 14.0f, 240.0f);
        return FMath::RadiansToDegrees(2.0f * FMath::Atan(SensorWidthMm / (2.0f * Clamped)));
    }

    float FocalMmFromFov(float FovDeg)
    {
        const float HalfRad = FMath::DegreesToRadians(FMath::Clamp(FovDeg, 8.0f, 110.0f) * 0.5f);
        return SensorWidthMm / (2.0f * FMath::Tan(HalfRad));
    }

    FString SpectrumHintForX09Arc(const FString& ArcId)
    {
        if (ArcId == TEXT("A"))
        {
            return TEXT("弧像 A · NIRISS 发射线：Hβ 486nm / [O III] 501nm（z≈7.66）");
        }
        if (ArcId == TEXT("B"))
        {
            return TEXT("弧像 B · NIRISS 发射线：Hβ 486nm / [O III] 501nm（与 A 完全吻合）");
        }
        if (ArcId == TEXT("C"))
        {
            return TEXT("弧像 C · NIRISS 特征偏移：无匹配 Hβ/[O III] 双峰（独立背景源）");
        }
        return TEXT("拖动准星对准发光弧像，或直接轻点弧像进行光谱核验");
    }
}

AArkCameraPawn::AArkCameraPawn()
{
    PrimaryActorTick.bCanEverTick = true;

    RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
    SetRootComponent(RootScene);

    ViewCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("ViewCamera"));
    ViewCamera->SetupAttachment(RootScene);
    ViewCamera->bConstrainAspectRatio = false;

    ProbeSpotLight = CreateDefaultSubobject<USpotLightComponent>(TEXT("ProbeSpotLight"));
    ProbeSpotLight->SetupAttachment(ViewCamera);
    ProbeSpotLight->SetIntensityUnits(ELightUnits::Candelas);
    ProbeSpotLight->SetIntensity(8.0f);
    ProbeSpotLight->SetAttenuationRadius(650.0f);
    ProbeSpotLight->SetInnerConeAngle(16.0f);
    ProbeSpotLight->SetOuterConeAngle(36.0f);
    ProbeSpotLight->SetCastShadows(false);
    ProbeSpotLight->SetVisibility(false);
}

void AArkCameraPawn::BeginPlay()
{
    Super::BeginPlay();

    CacheSkyMaterial();
    FindSectorAnchors();
    ConfigureForCurrentSector();

    if (UGameInstance* GI = GetGameInstance())
    {
        if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
        {
            FArkPhotoReplayRecord Pending;
            if (Survey->ConsumePendingReplay(Pending))
            {
                ApplyReplayRecord(Pending);
            }
            if (Survey->IsSectorCompleted(CurrentSector))
            {
                Telemetry.bMissionCompleted = true;
            }
        }
    }
}

void AArkCameraPawn::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    const float ClampedDt = FMath::Clamp(DeltaSeconds, 0.001f, 0.05f);

    if (FMath::Abs(ZoomHoldAxis) > 0.01f
        && (CameraMode == EArkCameraMode::OrbitInspect || CameraMode == EArkCameraMode::OrbitBody))
    {
        // 长按放大/缩小按钮：指数级平滑无极缩放（1 m ↔ 50,000 km）
        const float ZoomMul = FMath::Exp(-ZoomHoldAxis * 2.25f * ClampedDt);
        TargetOrbitDistance = FMath::Clamp(TargetOrbitDistance * ZoomMul, MinOrbitDistance, MaxOrbitDistance);
    }

    const FVector PreviousShipPosition = ShipLocation;
    if (HasLocalTour())
    {
        UpdateLocalTour(FMath::Max(DeltaSeconds, 0.0f));
    }
    if (CameraMode == EArkCameraMode::OrbitInspect)
    {
        if (!HasLocalTour() && (CurrentSector == EArkSectorKind::Mooring_E04
            || CurrentSector == EArkSectorKind::SolarSystem_Cruise
            || CurrentSector == EArkSectorKind::Galactic_Cruise
            || CurrentSector == EArkSectorKind::Extragalactic_Cruise))
        {
            UpdateMoonshipFlight(ClampedDt);
        }
        UpdateOrbitCamera(ClampedDt);
    }
    else if (CameraMode == EArkCameraMode::OrbitBody)
    {
        OrbitFocus = CurrentBodyOrbitCenter;
        // 绕天体 360° 模式：单指拖动 360° 环绕，左手摇杆亦可辅助绕行与无极拉近拉远
        if (!HasLocalTour() && !MoveStick.IsNearlyZero(0.02f))
        {
            TargetOrbitYaw += MoveStick.X * 68.0f * ClampedDt;
            const float ZoomRate = FMath::Exp(-MoveStick.Y * 1.65f * ClampedDt);
            TargetOrbitDistance = FMath::Clamp(TargetOrbitDistance * ZoomRate, MinOrbitDistance, MaxOrbitDistance);
        }
        if (!HasLocalTour() && FMath::Abs(AltitudeAxis) > 0.02f)
        {
            TargetOrbitPitch = FMath::Clamp(TargetOrbitPitch - AltitudeAxis * 52.0f * ClampedDt, -85.0f, 85.0f);
        }
        UpdateOrbitCamera(ClampedDt);
    }
    else if (HasLocalTour())
    {
        SetActorLocationAndRotation(GetActorLocation() + ShipLocation - PreviousShipPosition,
            FRotator(FlightPitch, FlightYaw, 0.0f));
    }
    else
    {
        UpdateProbeFlight(ClampedDt);
    }

    UpdateDriveGlow(ClampedDt);

    // 银河天穹随镜头实时居中并按当前视距动态扩张，确保 50,000 km 级无限缩小永不裁剪天体！
    UpdateSkyDomeTransform();

    if (CurrentSector == EArkSectorKind::TitanRadar_S15)
    {
        UpdateS15RadarMaterials(ClampedDt);
    }

    UpdateSurveyTelemetry(ClampedDt);

    if (ShutterFlashAlpha > 0.0f)
    {
        ShutterFlashAlpha = FMath::Max(0.0f, ShutterFlashAlpha - ClampedDt * 4.5f);
    }
    if (Telemetry.ToastRemainingSec > 0.0f)
    {
        Telemetry.ToastRemainingSec = FMath::Max(0.0f, Telemetry.ToastRemainingSec - ClampedDt);
    }
    if (BoundaryWarningCooldown > 0.0f)
    {
        BoundaryWarningCooldown = FMath::Max(0.0f, BoundaryWarningCooldown - ClampedDt);
    }

    if (AActor* Cloud = OrbitalCloudActor.Get())
    {
        Cloud->AddActorLocalRotation(FRotator(0.0f, 0.08f * ClampedDt, 0.0f));
    }
}

AActor* AArkCameraPawn::FindActorWithTag(FName Tag) const
{
    TArray<AActor*> Found;
    UGameplayStatics::GetAllActorsWithTag(GetWorld(), Tag, Found);
    return Found.Num() > 0 ? Found[0] : nullptr;
}

void AArkCameraPawn::CacheSkyMaterial()
{
    DeepSpaceSkyActor = FindActorWithTag(TEXT("DeepSpaceSky"));
    if (DeepSpaceSkyActor)
    {
        if (UStaticMeshComponent* Mesh = DeepSpaceSkyActor->FindComponentByClass<UStaticMeshComponent>())
        {
            if (Mesh->Mobility != EComponentMobility::Movable)
            {
                Mesh->SetMobility(EComponentMobility::Movable);
            }
            if (UMaterialInterface* BaseMat = Mesh->GetMaterial(0))
            {
                SkyDynamicMaterial = Mesh->CreateDynamicMaterialInstance(0, BaseMat);
            }
        }
    }
}

void AArkCameraPawn::UpdateSkyDomeTransform()
{
    if (!DeepSpaceSkyActor)
    {
        return;
    }
    if (CurrentSector == EArkSectorKind::Mooring_E04
        || CurrentSector == EArkSectorKind::SolarSystem_Cruise
        || CurrentSector == EArkSectorKind::Galactic_Cruise
        || CurrentSector == EArkSectorKind::Extragalactic_Cruise)
    {
        DeepSpaceSkyActor->SetActorLocation(GetActorLocation());
        // 天穹单位球半径约 50cm：动态令天穹半径 >= 3.0 × OrbitDistance（下限 1,200 km，上限 150,000 km），无限拉远零裁边
        const float DesiredScale = FMath::Clamp(FMath::Max(2400000.0f, OrbitDistance * 0.06f), 2400000.0f, 300000000.0f);
        DeepSpaceSkyActor->SetActorScale3D(FVector(DesiredScale));
    }
}

void AArkCameraPawn::UpdateActiveBodyIsolation()
{
    if (CurrentSector == EArkSectorKind::SolarSystem_Cruise)
    {
        const bool bIsOverview = (ActiveSolarBody == EArkSolarBody::S00_Overview);
        for (const TWeakObjectPtr<AActor>& WeakOrr : SolarOrreryActors)
        {
            if (AActor* A = WeakOrr.Get())
            {
                A->SetActorHiddenInGame(!bIsOverview);
            }
        }
        const FName ActiveTag(*FString::Printf(TEXT("SolarBody_%s"), *UArkSurveySubsystem::GetSolarBodyCode(ActiveSolarBody)));
        for (const TWeakObjectPtr<AActor>& WeakBody : SolarBodyActors)
        {
            if (AActor* A = WeakBody.Get())
            {
                bool bShow = !bIsOverview && A->ActorHasTag(ActiveTag);
                if (bShow && ActiveSolarBody == EArkSolarBody::S01_Sun)
                {
                    if (A->ActorHasTag(TEXT("S01_SunLoops171")))
                    {
                        bShow = (ActiveSunBand == 0);
                    }
                    else if (A->ActorHasTag(TEXT("S01_SunLoops304")))
                    {
                        bShow = (ActiveSunBand == 2);
                    }
                }
                A->SetActorHiddenInGame(!bShow);
            }
        }
    }
    else if (CurrentSector == EArkSectorKind::Galactic_Cruise)
    {
        const FString Code = UArkSurveySubsystem::GetGalacticBodyCode(ActiveGalacticBody);
        const FName ActiveTag(*FString::Printf(TEXT("GalacticBody_%s"), *Code));
        const bool bStellarCluster = BuildStellarLayer(Code, SectorOriginCenter, FQuat::Identity)
            && ActiveGalacticBody == EArkGalacticBody::G07_M13;
        for (const TWeakObjectPtr<AActor>& WeakBody : GalacticBodyActors)
        {
            if (AActor* A = WeakBody.Get())
            {
                A->SetActorHiddenInGame(bStellarCluster || !A->ActorHasTag(ActiveTag));
            }
        }
    }
    else if (CurrentSector == EArkSectorKind::Extragalactic_Cruise)
    {
        const FString Code = UArkSurveySubsystem::GetExtragalacticBodyCode(ActiveExtragalacticBody);
        const FName ActiveTag(*FString::Printf(TEXT("ExtragalacticBody_%s"), *Code));
        FQuat BodyRotation = FQuat::Identity;
        AActor* ActiveBody = nullptr;
        for (const TWeakObjectPtr<AActor>& WeakBody : ExtragalacticBodyActors)
        {
            if (AActor* A = WeakBody.Get())
            {
                A->SetActorHiddenInGame(!A->ActorHasTag(ActiveTag));
                if (A->ActorHasTag(ActiveTag))
                {
                    ActiveBody = A;
                    BodyRotation = A->GetActorQuat();
                }
            }
        }
        PrepareRegionView(ActiveBody);
        BuildStellarLayer(Code, SectorOriginCenter, BodyRotation);
    }
}

void AArkCameraPawn::CaptureInitialViewSnapshot()
{
    InitialView.bValid = true;
    InitialView.CameraMode = CameraMode;
    InitialView.OrbitFocus = OrbitFocus;
    InitialView.OrbitDistance = OrbitDistance;
    InitialView.OrbitYaw = OrbitYaw;
    InitialView.OrbitPitch = OrbitPitch;
    InitialView.ShipLocation = ShipLocation;
    InitialView.ShipYaw = ShipYaw;
    InitialView.CameraLocation = GetActorLocation();
    InitialView.CameraRotation = GetActorRotation();
    InitialView.FocalLengthMm = FocalLengthMm;
    InitialView.ExposureEV = ExposureEV;
    InitialView.Waveband = Waveband;
    InitialView.ActiveSunBand = ActiveSunBand;
}

void AArkCameraPawn::FindSectorAnchors()
{
    EarthActor = FindActorWithTag(TEXT("EarthDisc"));
    OrbitalEarthActor = FindActorWithTag(TEXT("E04_EarthOrbital"));
    OrbitalCloudActor = FindActorWithTag(TEXT("E04_EarthClouds"));
    if (!OrbitalCloudActor.IsValid())
    {
        OrbitalCloudActor = FindActorWithTag(TEXT("SolarEarthClouds"));
    }

    if (AActor* OE = OrbitalEarthActor.Get())
    {
        bHasOrbitalEarth = true;
        OrbitalEarthCenter = OE->GetActorLocation();
        OrbitalEarthRadiusCm = FMath::Max(100000.0f, OE->GetActorScale3D().X * 100.0f);
        CurrentBodyOrbitCenter = OrbitalEarthCenter;
        CurrentBodyOrbitRadiusCm = OrbitalEarthRadiusCm;
    }
    else
    {
        bHasOrbitalEarth = false;
    }

    // 缓存太阳系全景与 16 天体锚点（SolarAnchor_Overview + SolarAnchor_S01 .. SolarAnchor_S16）
    SolarBodyCenters.Empty();
    SolarBodyRadiiCm.Empty();
    TArray<AActor*> SolarAnchors;
    UGameplayStatics::GetAllActorsWithTag(GetWorld(), TEXT("SolarAnchor"), SolarAnchors);
    for (AActor* Anchor : SolarAnchors)
    {
        if (!Anchor) continue;
        int32 BodyIdx = -1;
        float RadiusKm = 20.0f;
        for (const FName& Tag : Anchor->Tags)
        {
            const FString TagStr = Tag.ToString();
            if (TagStr == TEXT("SolarAnchor_Overview"))
            {
                BodyIdx = static_cast<int32>(EArkSolarBody::S00_Overview);
            }
            else if (TagStr.StartsWith(TEXT("SolarAnchor_S")))
            {
                const int32 Num = FCString::Atoi(*TagStr.Mid(13));
                if (Num >= 1 && Num <= 16)
                {
                    BodyIdx = Num - 1;
                }
            }
            else if (TagStr.StartsWith(TEXT("RadiusKm_")))
            {
                RadiusKm = FMath::Max(5.0f, FCString::Atof(*TagStr.Mid(9)));
            }
        }
        if (BodyIdx >= 0 && BodyIdx <= 16)
        {
            const EArkSolarBody Body = static_cast<EArkSolarBody>(BodyIdx);
            SolarBodyCenters.Add(Body, Anchor->GetActorLocation());
            SolarBodyRadiiCm.Add(Body, RadiusKm * 100000.0f);
        }
    }

    // 缓存银河系 12 奇观锚点（GalacticAnchor_G01 .. G12）与 G02 天狼双星锚点
    GalacticBodyCenters.Empty();
    GalacticBodyRadiiCm.Empty();
    TArray<AActor*> GalacticAnchors;
    UGameplayStatics::GetAllActorsWithTag(GetWorld(), TEXT("GalacticAnchor"), GalacticAnchors);
    for (AActor* Anchor : GalacticAnchors)
    {
        if (!Anchor) continue;
        int32 GIdx = -1;
        float RadiusKm = 26.0f;
        for (const FName& Tag : Anchor->Tags)
        {
            const FString TagStr = Tag.ToString();
            if (TagStr.StartsWith(TEXT("GalacticAnchor_G")))
            {
                const int32 Num = FCString::Atoi(*TagStr.Mid(16));
                if (Num >= 1 && Num <= 12)
                {
                    GIdx = Num - 1;
                }
            }
            else if (TagStr.StartsWith(TEXT("RadiusKm_")))
            {
                RadiusKm = FMath::Max(10.0f, FCString::Atof(*TagStr.Mid(9)));
            }
        }
        if (GIdx >= 0 && GIdx < 12)
        {
            const EArkGalacticBody Body = static_cast<EArkGalacticBody>(GIdx);
            GalacticBodyCenters.Add(Body, Anchor->GetActorLocation());
            GalacticBodyRadiiCm.Add(Body, RadiusKm * 100000.0f);
        }
    }
    G02SiriusAAnchor = FindActorWithTag(TEXT("G02_SiriusA_Anchor"));
    G02SiriusBAnchor = FindActorWithTag(TEXT("G02_SiriusB_Anchor"));
    S01SunGlobeActor = FindActorWithTag(TEXT("S01_SunGlobe"));
    S01SunLoops171Actor = FindActorWithTag(TEXT("S01_SunLoops171"));
    if (!S01SunLoops171Actor.IsValid())
    {
        S01SunLoops171Actor = FindActorWithTag(TEXT("S01_SunLoops"));
    }
    S01SunLoops304Actor = FindActorWithTag(TEXT("S01_SunLoops304"));

    // 缓存巡航星体演员表以支持单星隔离（无限拉远至 50,000 km 绝不串台入镜）
    SolarBodyActors.Reset();
    SolarOrreryActors.Reset();
    GalacticBodyActors.Reset();
    ExtragalacticBodyActors.Reset();
    {
        TArray<AActor*> Found;
        UGameplayStatics::GetAllActorsWithTag(GetWorld(), TEXT("SolarBody"), Found);
        UMaterialInterface* RingDust = nullptr;
        for (AActor* A : Found)
        {
            SolarBodyActors.Add(A);
            if (!A || !A->ActorHasTag(TEXT("SolarBody_S11"))) continue;
            UStaticMeshComponent* Part = A->FindComponentByClass<UStaticMeshComponent>();
            if (!Part || !Part->GetStaticMesh()) continue;
            // 除球面外，导入的两个极区薄云和十三道环带都需要恢复透光率。
            const FVector Extent = Part->GetStaticMesh()->GetBoundingBox().GetExtent();
            if (Extent.GetMin() > Extent.GetMax() * 0.33) continue;
            if (!RingDust) RingDust = LoadObject<UMaterialInterface>(nullptr,
                TEXT("/Game/Voyage/Solar/Materials/M_UranusDust.M_UranusDust"));
            if (RingDust)
            {
                Part->SetMaterial(0, RingDust);
                Part->SetTranslucentSortPriority(1);
            }
        }
        Found.Reset();
        UGameplayStatics::GetAllActorsWithTag(GetWorld(), TEXT("SolarOrrery"), Found);
        for (AActor* A : Found) SolarOrreryActors.Add(A);
        Found.Reset();
        UGameplayStatics::GetAllActorsWithTag(GetWorld(), TEXT("GalacticBody"), Found);
        for (AActor* A : Found) GalacticBodyActors.Add(A);
        Found.Reset();
        UGameplayStatics::GetAllActorsWithTag(GetWorld(), TEXT("ExtragalacticBody"), Found);
        for (AActor* A : Found) ExtragalacticBodyActors.Add(A);
    }

    // 缓存河外星系 8 大星系锚点（ExtragalacticAnchor_X01..X07, X09）
    ExtragalacticBodyCenters.Empty();
    ExtragalacticBodyRadiiCm.Empty();
    TArray<AActor*> ExtraAnchors;
    UGameplayStatics::GetAllActorsWithTag(GetWorld(), TEXT("ExtragalacticAnchor"), ExtraAnchors);
    for (AActor* Anchor : ExtraAnchors)
    {
        if (!Anchor) continue;
        int32 XIdx = -1;
        float RadiusKm = 32.0f;
        for (const FName& Tag : Anchor->Tags)
        {
            const FString TagStr = Tag.ToString();
            if (TagStr.StartsWith(TEXT("ExtragalacticAnchor_X")))
            {
                const int32 Num = FCString::Atoi(*TagStr.Mid(21));
                if (Num >= 1 && Num <= 7) XIdx = Num - 1;
                else if (Num == 9) XIdx = 7;
            }
            else if (TagStr.StartsWith(TEXT("RadiusKm_")))
            {
                RadiusKm = FMath::Max(10.0f, FCString::Atof(*TagStr.Mid(9)));
            }
        }
        if (XIdx >= 0 && XIdx < 8)
        {
            const EArkExtragalacticBody Body = static_cast<EArkExtragalacticBody>(XIdx);
            ExtragalacticBodyCenters.Add(Body, Anchor->GetActorLocation());
            ExtragalacticBodyRadiiCm.Add(Body, RadiusKm * 100000.0f);
        }
    }

    // E06 / K09 / RigCheck
    E06CoveredCamera = FindActorWithTag(TEXT("E06_Covered"));
    K09GateEnterActor = FindActorWithTag(TEXT("GateEnter"));
    K09GateExitActor = FindActorWithTag(TEXT("GateExit"));
    K09PhotoStationActor = FindActorWithTag(TEXT("PhotoStation"));
    K09ApproachCamera = FindActorWithTag(TEXT("K09_Approach"));
    RigCheckCamera = FindActorWithTag(TEXT("RigCheckCamera"));

    // P3 S15 土卫六雷达
    S15DefaultCamera = FindActorWithTag(TEXT("S15_DefaultView"));
    K25LakeAnchors.Reset();
    K25HazeDynamicMats.Reset();
    K25RadarDynamicMat = nullptr;
    {
        TArray<AActor*> Anchors;
        UGameplayStatics::GetAllActorsWithTag(GetWorld(), TEXT("K25_LakeAnchor"), Anchors);
        for (AActor* A : Anchors) { K25LakeAnchors.Add(A); }

        if (AActor* RadarActor = FindActorWithTag(TEXT("K25_RadarOverlay")))
        {
            if (UStaticMeshComponent* Comp = RadarActor->FindComponentByClass<UStaticMeshComponent>())
            {
                if (UMaterialInterface* Mat = Comp->GetMaterial(0))
                {
                    K25RadarDynamicMat = Comp->CreateDynamicMaterialInstance(0, Mat);
                }
            }
        }
        TArray<AActor*> HazeActors;
        UGameplayStatics::GetAllActorsWithTag(GetWorld(), TEXT("K25_MethaneHaze"), HazeActors);
        for (AActor* H : HazeActors)
        {
            if (!H) continue;
            if (UStaticMeshComponent* Comp = H->FindComponentByClass<UStaticMeshComponent>())
            {
                if (UMaterialInterface* Mat = Comp->GetMaterial(0))
                {
                    K25HazeDynamicMats.Add(Comp->CreateDynamicMaterialInstance(0, Mat));
                }
            }
        }
    }

    // P4 G04 猎户座中继
    G04DefaultCamera = FindActorWithTag(TEXT("G04_DefaultView"));
    G04EntryActor = FindActorWithTag(TEXT("G04_Entry"));
    G04ExitActor = FindActorWithTag(TEXT("G04_Exit"));

    // P5 X09 引力透镜配对
    X09DefaultCamera = FindActorWithTag(TEXT("X09_DefaultView"));
    X09Arcs.Reset();
    {
        TArray<AActor*> ArcActors;
        UGameplayStatics::GetAllActorsWithTag(GetWorld(), TEXT("X09_Arc"), ArcActors);
        for (AActor* A : ArcActors)
        {
            if (!A) continue;
            FArkX09ArcEntry Entry;
            Entry.Actor = A;
            for (const FName& T : A->Tags)
            {
                const FString S = T.ToString();
                if (S.StartsWith(TEXT("ArcID_"))) Entry.ArcId = S.Mid(6);
                else if (S.StartsWith(TEXT("ArcGroup_"))) Entry.Group = S.Mid(9);
            }
            if (!Entry.ArcId.IsEmpty())
            {
                X09Arcs.Add(Entry);
            }
        }
    }
}

void AArkCameraPawn::BindMoonshipHierarchy()
{
    if (MoonshipPivotActor || !GetWorld())
    {
        return;
    }

    TArray<AActor*> ShipParts;
    UGameplayStatics::GetAllActorsWithTag(GetWorld(), TEXT("E04_Moonship"), ShipParts);
    if (ShipParts.Num() == 0)
    {
        return;
    }

    FActorSpawnParameters SpawnParams;
    SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    MoonshipPivotActor = GetWorld()->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
    if (!MoonshipPivotActor)
    {
        return;
    }

    USceneComponent* PivotRoot = NewObject<USceneComponent>(MoonshipPivotActor, TEXT("MoonshipPivotRoot"));
    PivotRoot->SetMobility(EComponentMobility::Movable);
    PivotRoot->RegisterComponent();
    MoonshipPivotActor->SetRootComponent(PivotRoot);
    MoonshipPivotActor->SetActorLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);

    MoonshipActors.Reset();
    const FAttachmentTransformRules KeepWorld(EAttachmentRule::KeepWorld, true);
    for (AActor* Part : ShipParts)
    {
        if (!Part) continue;
        MoonshipActors.Add(Part);
        if (USceneComponent* PartRoot = Part->GetRootComponent())
        {
            PartRoot->SetMobility(EComponentMobility::Movable);
        }
        Part->AttachToActor(MoonshipPivotActor, KeepWorld);
        UStaticMeshComponent* Mesh = Part->FindComponentByClass<UStaticMeshComponent>();
        if (Mesh && (Part->ActorHasTag(TEXT("Layer_Hull")) || Part->ActorHasTag(TEXT("Layer_Dock06"))))
        {
            HullCollisionParts.Add(Mesh);
            if (Part->ActorHasTag(TEXT("Layer_Hull")))
            {
                HullBeamCm = FMath::Max(HullBeamCm, float(Mesh->Bounds.BoxExtent.X * 2.0));
            }
        }
        const bool bLayerDrive = Part->ActorHasTag(TEXT("Layer_Drive"));
        if (Mesh && (bLayerDrive || Part->ActorHasTag(TEXT("V7_Thrusters"))))
        {
            const int32 Slot = Mesh->GetMaterialIndex(bLayerDrive ? TEXT("M_LS_DriveCore") : TEXT("MI_V7_EngineCore"));
            UMaterialInterface* Core = Slot != INDEX_NONE ? Mesh->GetMaterial(Slot) : nullptr;
            if (Core && Core->GetScalarParameterValue(FMaterialParameterInfo(TEXT("EmissiveStrength")), CruiseEmission))
            {
                DriveCoreMaterial = Mesh->CreateDynamicMaterialInstance(Slot);
                DriveEmission = CruiseEmission;
            }
        }
    }

    HabitatLightComponents.Reset();
    TArray<AActor*> PointLights;
    UGameplayStatics::GetAllActorsOfClass(GetWorld(), APointLight::StaticClass(), PointLights);
    for (AActor* LightActor : PointLights)
    {
        if (LightActor && (LightActor->ActorHasTag(TEXT("Layer_HabitatLight")) || LightActor->ActorHasTag(TEXT("V7_HabitatLight"))))
        {
            if (USceneComponent* LightRoot = LightActor->GetRootComponent())
            {
                LightRoot->SetMobility(EComponentMobility::Movable);
            }
            LightActor->AttachToActor(MoonshipPivotActor, KeepWorld);
            if (UPointLightComponent* PLC = LightActor->FindComponentByClass<UPointLightComponent>())
            {
                HabitatLightComponents.Add(PLC);
            }
        }
    }
}

void AArkCameraPawn::ResetMoonshipTransform()
{
    ShipLocation = FVector::ZeroVector;
    ShipVelocity = FVector::ZeroVector;
    ShipYaw = 0.0f;
    ShipTargetYaw = 0.0f;
    ShipRollBank = 0.0f;
    if (MoonshipPivotActor)
    {
        MoonshipPivotActor->SetActorLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
    }
}

void AArkCameraPawn::WarpToSolarBody(EArkSolarBody TargetBody)
{
    if (HasLocalTour() && TargetBody == ActiveSolarBody)
    {
        return;
    }
    if (HasLocalTour())
    {
        SuspendLocalTour();
        ShipLocalFocusOffset = FVector(0.0f, -6500.0f, 1000.0f);
    }
    TourState = EArkLocalTour::Inactive;
    TourProgress = 0.0f;
    ActiveSolarBody = TargetBody;
    Telemetry.ActiveSolarBody = TargetBody;
    if (UGameInstance* GI = GetGameInstance())
    {
        if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
        {
            Survey->SetPendingSolarBody(TargetBody);
        }
    }

    const FVector* FoundCenter = SolarBodyCenters.Find(TargetBody);
    const float* FoundRadius = SolarBodyRadiiCm.Find(TargetBody);
    const FVector BodyCenter = FoundCenter ? *FoundCenter : FVector::ZeroVector;
    const float BodyRadiusCm = FoundRadius ? *FoundRadius : 2800000.0f;

    ShipVelocity = FVector::ZeroVector;
    FlightVelocity = FVector::ZeroVector;
    ShipRollBank = 0.0f;
    CameraMode = EArkCameraMode::OrbitInspect;

    if (TargetBody == EArkSolarBody::S00_Overview)
    {
        Telemetry.ActiveSolarName = TEXT("太阳系全景 · 恒星与八大行星");
        Telemetry.ActiveSolarFact = UArkSurveySubsystem::GetSolarBodyFact(TargetBody);

        bHasOrbitalEarth = false;
        SectorOriginCenter = BodyCenter;
        SectorOuterRadiusCm = 9500000.0f;

        // 月舰悬停在全景星台前景下方，背后太阳(左) → 水·金·地·火·木·土(环)·天(环)·海(右) 全部 100% 同框陈列
        ShipLocation = BodyCenter + FVector(0.0f, -6160000.0f, -52000.0f);
        ShipYaw = ShipTargetYaw = -16.0f;
        if (MoonshipPivotActor)
        {
            MoonshipPivotActor->SetActorLocationAndRotation(ShipLocation, FRotator(0.0f, ShipYaw, 0.0f));
        }

        ShipLocalFocusOffset = FVector(0.0f, 0.0f, 36000.0f);
        OrbitFocus = ShipLocation + ShipLocalFocusOffset;
        OrbitDistance = TargetOrbitDistance = 240000.0f;
        MinOrbitDistance = 100.0f;
        MaxOrbitDistance = 5000000000.0f;
        OrbitYaw = TargetOrbitYaw = -90.0f;
        OrbitPitch = TargetOrbitPitch = -2.0f;
        ExposureEV = 0.25f;
        DefaultExposureEV = 0.25f;
        UpdateActiveBodyIsolation();
        ApplyOpticsSettings();

        UpdateOrbitCamera(1.0f);
        UpdateSkyDomeTransform();
        CaptureInitialViewSnapshot();
        Telemetry.ObjectiveHint = TEXT("太阳系全景 · 点击上方行星名一键跃迁 · 双指/按钮可无极缩放 · 一键还原初始视角");
        ShowToast(TEXT("★ 太阳系八大行星全景总览 · 点击上方行星名一键跃迁 360° 观星"), true, 4.2f);
        return;
    }

    Telemetry.ActiveSolarName = FString::Printf(TEXT("%s %s"),
        *UArkSurveySubsystem::GetSolarBodyCode(TargetBody),
        *UArkSurveySubsystem::GetSolarBodyName(TargetBody));
    Telemetry.ActiveSolarFact = UArkSurveySubsystem::GetSolarBodyFact(TargetBody);

    bHasOrbitalEarth = true;
    OrbitalEarthCenter = BodyCenter;
    OrbitalEarthRadiusCm = BodyRadiusCm;
    CurrentBodyOrbitCenter = BodyCenter;
    CurrentBodyOrbitRadiusCm = BodyRadiusCm;
    SectorOriginCenter = BodyCenter;
    SectorOuterRadiusCm = FMath::Max(60000000.0f, BodyRadiusCm * 24.0f);

    // 将主舰停在天体受光侧，作为前景中的尺度参照。
    const FVector ShipOffsetDir = FVector(-0.78f, -0.52f, 0.34f).GetSafeNormal();
    const float ShipOrbitClearance = (TargetBody == EArkSolarBody::S10_Saturn)
        ? BodyRadiusCm * 3.45f
        : ((TargetBody == EArkSolarBody::S11_Uranus) ? BodyRadiusCm * 2.75f : FMath::Max(1000000.0f, BodyRadiusCm * 1.55f));
    ShipLocation = BodyCenter + ShipOffsetDir * (BodyRadiusCm + ShipOrbitClearance);
    ShipYaw = ShipTargetYaw = -35.0f;
    if (MoonshipPivotActor)
    {
        MoonshipPivotActor->SetActorLocationAndRotation(ShipLocation, FRotator(0.0f, ShipYaw, 0.0f));
    }

    // 环绕距离以当前天体外缘为准，避免相机穿过不透明表面。
    // 采用真实大小层级初距（而非所有天体乘同一倍率），令太阳/木星/土星气势宏大、水星/月球/冥王星小巧可辨
    CameraMode = EArkCameraMode::OrbitBody;
    OrbitFocus = BodyCenter;
    ComputeBodyOrbitLimits(MinOrbitDistance, MaxOrbitDistance);

    float InitialDistCm = FMath::Max(BodyRadiusCm * 3.45f, 6400000.0f);
    float InitialYaw = -134.0f;
    float InitialPitch = -16.0f;
    if (TargetBody == EArkSolarBody::S01_Sun)
    {
        // 正对观测面，给太阳边缘的磁弧留出空间。
        InitialDistCm = BodyRadiusCm * 4.85f;
        InitialYaw = -90.0f;
        InitialPitch = -6.0f;
        SetSunBand(ActiveSunBand);
    }
    else if (TargetBody == EArkSolarBody::S03_Venus || TargetBody == EArkSolarBody::S04_Earth)
    {
        InitialDistCm = FMath::Max(InitialDistCm, BodyRadiusCm * 4.75f);
    }
    else if (TargetBody == EArkSolarBody::S07_Jupiter)
    {
        InitialDistCm = BodyRadiusCm * 3.95f;
        InitialYaw = -132.0f;
        InitialPitch = -14.0f;
    }
    else if (TargetBody == EArkSolarBody::S10_Saturn)
    {
        // 土星含 F 环跨度约 108 km：初距 5.6x 半径（~201 km）+ 全受光金面角度，整副土星环完整居中且可 360° 绕顶/底/背面并拉远至 790 km！
        InitialDistCm = BodyRadiusCm * 5.60f;
        InitialYaw = -75.0f;
        InitialPitch = -24.0f;
    }
    else if (TargetBody == EArkSolarBody::S11_Uranus)
    {
        InitialDistCm = BodyRadiusCm * 4.65f;
        InitialYaw = -22.0f;
        InitialPitch = -34.0f;
    }
    else if (TargetBody == EArkSolarBody::S12_Neptune)
    {
        InitialDistCm = BodyRadiusCm * 3.95f;
        InitialYaw = -136.0f;
        InitialPitch = -16.0f;
    }

    OrbitDistance = TargetOrbitDistance = FMath::Clamp(InitialDistCm, MinOrbitDistance, MaxOrbitDistance);
    OrbitYaw = TargetOrbitYaw = InitialYaw;
    OrbitPitch = TargetOrbitPitch = InitialPitch;

    // S01 太阳采用 0.0 EV 标准曝光，与源 Blender S01-太阳.blend 基准对照严格一致
    ExposureEV = (TargetBody == EArkSolarBody::S01_Sun) ? 0.0f : 0.25f;
    DefaultExposureEV = ExposureEV;
    UpdateActiveBodyIsolation();
    ApplyOpticsSettings();

    if (CurrentSector == EArkSectorKind::SolarSystem_Cruise && FoundCenter && FoundRadius
        && (TargetBody == EArkSolarBody::S05_Moon || TargetBody == EArkSolarBody::S10_Saturn))
    {
        StartLocalTour();
        UpdateOrbitCamera(1.0f);
        UpdateSkyDomeTransform();
        CaptureInitialViewSnapshot();
        Telemetry.ObjectiveHint = GetTourHint();
        ShowToast(TargetBody == EArkSolarBody::S05_Moon ? TEXT("月球 · 月面掠飞") : TEXT("土星 · 环面掠飞"),
            true, 2.2f);
        return;
    }
    UpdateOrbitCamera(1.0f);
    UpdateSkyDomeTransform();
    CaptureInitialViewSnapshot();
    Telemetry.ObjectiveHint = TEXT("拖动屏幕环绕 · 双指或长按调整距离 · 一键还原初始视角");
    ShowToast(FString::Printf(TEXT("★ 已跃迁至 %s · %s"), *Telemetry.ActiveSolarName, *Telemetry.ActiveSolarFact), true, 4.2f);
}

void AArkCameraPawn::StepSolarBody(int32 Delta)
{
    if (CurrentSector != EArkSectorKind::SolarSystem_Cruise)
    {
        return;
    }
    static const EArkSolarBody Order[] = {
        EArkSolarBody::S00_Overview,
        EArkSolarBody::S01_Sun,
        EArkSolarBody::S02_Mercury,
        EArkSolarBody::S03_Venus,
        EArkSolarBody::S04_Earth,
        EArkSolarBody::S05_Moon,
        EArkSolarBody::S06_Mars,
        EArkSolarBody::S07_Jupiter,
        EArkSolarBody::S08_Io,
        EArkSolarBody::S09_Europa,
        EArkSolarBody::S10_Saturn,
        EArkSolarBody::S14_Enceladus,
        EArkSolarBody::S15_Titan,
        EArkSolarBody::S11_Uranus,
        EArkSolarBody::S12_Neptune,
        EArkSolarBody::S13_Triton,
        EArkSolarBody::S16_Pluto,
    };
    constexpr int32 Count = UE_ARRAY_COUNT(Order);
    int32 CurIdx = 0;
    for (int32 i = 0; i < Count; ++i)
    {
        if (Order[i] == ActiveSolarBody)
        {
            CurIdx = i;
            break;
        }
    }
    const int32 NextIdx = ((CurIdx + Delta) % Count + Count) % Count;
    WarpToSolarBody(Order[NextIdx]);
}

void AArkCameraPawn::WarpToGalacticBody(EArkGalacticBody TargetBody)
{
    LeaveDeepTour();
    ActiveGalacticBody = TargetBody;
    Telemetry.ActiveGalacticBody = TargetBody;
    Telemetry.ActiveGalacticName = FString::Printf(TEXT("%s %s"),
        *UArkSurveySubsystem::GetGalacticBodyCode(TargetBody),
        *UArkSurveySubsystem::GetGalacticBodyName(TargetBody));
    Telemetry.ActiveGalacticFact = UArkSurveySubsystem::GetGalacticBodyFact(TargetBody);

    if (UGameInstance* GI = GetGameInstance())
    {
        if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
        {
            Survey->SetPendingGalacticBody(TargetBody);
            Telemetry.bG02Completed = Survey->IsG02BaselineCompleted();
        }
    }

    ClearG02BaselineStations();

    const FVector* FoundCenter = GalacticBodyCenters.Find(TargetBody);
    const float* FoundRadius = GalacticBodyRadiiCm.Find(TargetBody);
    const FVector BodyCenter = FoundCenter ? *FoundCenter : FVector::ZeroVector;
    const float BodyRadiusCm = FoundRadius ? *FoundRadius : 2800000.0f;

    // 黑洞的不透明核心同时约束自由观察机与手动驾驶，防止从内侧看到背面。
    bHasOrbitalEarth = TargetBody == EArkGalacticBody::G12_SgrA;
    if (bHasOrbitalEarth)
    {
        OrbitalEarthCenter = BodyCenter;
        OrbitalEarthRadiusCm = BodyRadiusCm * 0.59f;
    }
    SectorOriginCenter = BodyCenter;
    SectorOuterRadiusCm = 55000000.0f;

    FVector FocusTarget = BodyCenter;
    FVector ApproachDir = FVector(-0.74f, -0.56f, 0.24f).GetSafeNormal();
    float ShipDistCm = FMath::Max(4800000.0f, BodyRadiusCm * 2.45f);
    float CamYawOffset = -2.0f;
    float PitchAboveShipDeg = 2.2f;
    if (TargetBody == EArkGalacticBody::G04_OrionM42 || TargetBody == EArkGalacticBody::G05_CrabM1
        || TargetBody == EArkGalacticBody::G06_RingM57)
    {
        // 正对 NASA/JWST/Hubble 观测视向入镜（微偏 4° 现立体层次），自由拖动可 360° 绕行并无限飞入星云内部！
        ApproachDir = FVector(-0.06f, -0.996f, 0.04f).GetSafeNormal();
        ShipDistCm = BodyRadiusCm * 3.15f;
    }
    else if (TargetBody == EArkGalacticBody::G08_Pillars || TargetBody == EArkGalacticBody::G09_Horsehead)
    {
        ApproachDir = FVector(-0.05f, -0.997f, 0.04f).GetSafeNormal();
        ShipDistCm = BodyRadiusCm * 2.85f;
    }
    else if (TargetBody == EArkGalacticBody::G10_Homunculus)
    {
        ApproachDir = FVector(-0.10f, -0.992f, 0.06f).GetSafeNormal();
        ShipDistCm = BodyRadiusCm * 3.05f;
    }
    else if (TargetBody == EArkGalacticBody::G11_HLTau || TargetBody == EArkGalacticBody::G12_SgrA)
    {
        // 原行星盘与人马座 A* 黑洞吸积盘：3/4 俯视角居中展现同心暗隙与纯黑事件视界阴影
        ApproachDir = FVector(-0.70f, -0.54f, 0.34f).GetSafeNormal();
        ShipDistCm = 5400000.0f;
    }
    else if (TargetBody == EArkGalacticBody::G02_Sirius)
    {
        // 天狼双星测绘起点：直接读取关卡精确锚点中点并沿垂直于 A-B 连线方向布站，保证天狼 A 与白矮星 B 同时居中清晰入镜
        if (G02SiriusAAnchor.IsValid() && G02SiriusBAnchor.IsValid())
        {
            const FVector PosA = G02SiriusAAnchor->GetActorLocation();
            const FVector PosB = G02SiriusBAnchor->GetActorLocation();
            FocusTarget = 0.5f * (PosA + PosB);
            FVector SepXY = PosA - PosB;
            SepXY.Z = 0.0f;
            FVector Perp = FVector(-SepXY.Y, SepXY.X, 0.0f).GetSafeNormal();
            if (Perp.Y > 0.0f) Perp = -Perp;
            ApproachDir = (Perp + FVector(0.0f, 0.0f, 0.14f)).GetSafeNormal();
        }
        else
        {
            FocusTarget = BodyCenter + FVector(-560000.0f, 208000.0f, -62000.0f);
            ApproachDir = FVector(-0.43f, -0.90f, 0.14f).GetSafeNormal();
        }
        ShipDistCm = 5400000.0f;
        CamYawOffset = 0.0f;
        PitchAboveShipDeg = 2.0f;
    }
    else if (TargetBody == EArkGalacticBody::G01_Proxima)
    {
        FocusTarget = BodyCenter + FVector(122000.0f, -201000.0f, -107000.0f);
        ApproachDir = FVector(-0.28f, -0.94f, 0.14f).GetSafeNormal();
        ShipDistCm = 5100000.0f;
        CamYawOffset = 0.0f;
    }
    else if (TargetBody == EArkGalacticBody::G03_Pleiades)
    {
        FocusTarget = BodyCenter + FVector(280000.0f, -120000.0f, 180000.0f);
        ApproachDir = FVector(-0.48f, -0.85f, 0.18f).GetSafeNormal();
        ShipDistCm = 4800000.0f;
        CamYawOffset = 0.0f;
    }
    else if (TargetBody == EArkGalacticBody::G07_M13)
    {
        ApproachDir = FVector(-0.74f, -0.58f, 0.24f).GetSafeNormal();
        ShipDistCm = FMath::Max(4600000.0f, BodyRadiusCm * 1.85f);
    }

    CurrentBodyOrbitCenter = FocusTarget;
    CurrentBodyOrbitRadiusCm = BodyRadiusCm;

    ShipLocation = FocusTarget + ApproachDir * ShipDistCm;
    ShipVelocity = FVector::ZeroVector;
    FlightVelocity = FVector::ZeroVector;
    ShipYaw = ShipTargetYaw = -32.0f;
    ShipRollBank = 0.0f;
    if (MoonshipPivotActor)
    {
        MoonshipPivotActor->SetActorLocationAndRotation(ShipLocation, FRotator(0.0f, ShipYaw, 0.0f));
    }

    const FVector CamFromTarget = (ShipLocation - FocusTarget).GetSafeNormal();
    const FRotator OutRot = CamFromTarget.Rotation();
    const bool bDefaultOrbitBody = (TargetBody != EArkGalacticBody::G02_Sirius);
    if (bDefaultOrbitBody)
    {
        // 根据独立天体的有效观测区间设置环绕距离。
        CameraMode = EArkCameraMode::OrbitBody;
        OrbitFocus = FocusTarget;
        ComputeBodyOrbitLimits(MinOrbitDistance, MaxOrbitDistance);
        OrbitDistance = TargetOrbitDistance = FMath::Clamp(ShipDistCm * 1.12f, MinOrbitDistance, MaxOrbitDistance);
        OrbitYaw = TargetOrbitYaw = OutRot.Yaw;
        OrbitPitch = TargetOrbitPitch = FMath::Clamp(-OutRot.Pitch - 2.0f, -82.0f, 82.0f);
    }
    else
    {
        CameraMode = EArkCameraMode::OrbitInspect;
        ShipLocalFocusOffset = FVector(0.0f, -6500.0f, 1000.0f);
        OrbitFocus = ShipLocation + FRotator(0.0f, ShipYaw, 0.0f).RotateVector(ShipLocalFocusOffset);
        OrbitDistance = TargetOrbitDistance = 178000.0f;
        MinOrbitDistance = 100.0f;
        MaxOrbitDistance = 5000000000.0f;
        OrbitYaw = TargetOrbitYaw = OutRot.Yaw + CamYawOffset;
        OrbitPitch = TargetOrbitPitch = FMath::Clamp(-OutRot.Pitch - PitchAboveShipDeg, -55.0f, 35.0f);
    }

    // 切至 G02 天狼双星时重置为正常亮曝光，让玩家亲手压低曝光分离天狼星 B 白矮星
    ExposureEV = (TargetBody == EArkGalacticBody::G02_Sirius) ? 0.35f : 0.20f;
    DefaultExposureEV = ExposureEV;
    UpdateActiveBodyIsolation();
    ApplyOpticsSettings();
    UpdateOrbitCamera(1.0f);
    UpdateSkyDomeTransform();
    CaptureInitialViewSnapshot();
    ShowToast(FString::Printf(TEXT("★ 已跃迁至 %s · %s"), *Telemetry.ActiveGalacticName, *Telemetry.ActiveGalacticFact), true, 4.2f);
}

void AArkCameraPawn::StepGalacticBody(int32 Delta)
{
    if (CurrentSector != EArkSectorKind::Galactic_Cruise)
    {
        return;
    }
    const int32 CurIdx = static_cast<int32>(ActiveGalacticBody);
    const int32 NextIdx = ((CurIdx + Delta) % 12 + 12) % 12;
    WarpToGalacticBody(static_cast<EArkGalacticBody>(NextIdx));
}

void AArkCameraPawn::WarpToExtragalacticBody(EArkExtragalacticBody TargetBody)
{
    LeaveDeepTour();
    ActiveExtragalacticBody = TargetBody;
    Telemetry.ActiveExtragalacticBody = TargetBody;
    Telemetry.ActiveExtragalacticName = FString::Printf(TEXT("%s %s"),
        *UArkSurveySubsystem::GetExtragalacticBodyCode(TargetBody),
        *UArkSurveySubsystem::GetExtragalacticBodyName(TargetBody));
    Telemetry.ActiveExtragalacticFact = UArkSurveySubsystem::GetExtragalacticBodyFact(TargetBody);

    if (UGameInstance* GI = GetGameInstance())
    {
        if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
        {
            Survey->SetPendingExtragalacticBody(TargetBody);
        }
    }

    const FVector* FoundCenter = ExtragalacticBodyCenters.Find(TargetBody);
    const float* FoundRadius = ExtragalacticBodyRadiiCm.Find(TargetBody);
    const FVector BodyCenter = FoundCenter ? *FoundCenter : FVector::ZeroVector;
    const float BodyRadiusCm = FoundRadius ? *FoundRadius : 3200000.0f;

    bHasOrbitalEarth = false;
    CurrentBodyOrbitCenter = BodyCenter;
    CurrentBodyOrbitRadiusCm = BodyRadiusCm;
    SectorOriginCenter = BodyCenter;
    SectorOuterRadiusCm = 80000000.0f;

    FVector ApproachDir = FVector(-0.12f, -0.93f, 0.34f).GetSafeNormal();
    float InitialDistCm = BodyRadiusCm * 2.95f;
    if (TargetBody == EArkExtragalacticBody::X02_Whirlpool)
    {
        ApproachDir = FVector(-0.24f, -0.92f, 0.30f).GetSafeNormal();
        InitialDistCm = BodyRadiusCm * 3.35f;
    }
    else if (TargetBody == EArkExtragalacticBody::X03_Needle)
    {
        // 体积盒绕竖轴旋转了负 28 度，沿局部短轴侧看核前尘带。
        ApproachDir = FRotator(-0.8f, -118.0f, 0.0f).Vector();
        InitialDistCm = BodyRadiusCm * 2.55f;
    }
    else if (TargetBody == EArkExtragalacticBody::X04_CigarM82)
    {
        ApproachDir = FVector(-0.08f, -0.994f, 0.07f).GetSafeNormal();
        InitialDistCm = BodyRadiusCm * 2.90f;
    }
    else if (TargetBody == EArkExtragalacticBody::X05_LMC
        || TargetBody == EArkExtragalacticBody::X06_Antennae
        || TargetBody == EArkExtragalacticBody::X07_CentaurusA
        || TargetBody == EArkExtragalacticBody::X09_SMACS0723)
    {
        ApproachDir = FVector(-0.07f, -0.996f, 0.05f).GetSafeNormal();
        // 广域包含两条潮汐尾。仅在镜头靠近时才移向双核。
        InitialDistCm = BodyRadiusCm * (TargetBody == EArkExtragalacticBody::X06_Antennae ? 4.85f : 3.05f);
    }

    ShipLocation = BodyCenter + ApproachDir * (BodyRadiusCm * 2.25f);
    ShipVelocity = FVector::ZeroVector;
    FlightVelocity = FVector::ZeroVector;
    ShipYaw = ShipTargetYaw = -32.0f;
    ShipRollBank = 0.0f;
    if (MoonshipPivotActor)
    {
        MoonshipPivotActor->SetActorLocationAndRotation(ShipLocation, FRotator(0.0f, ShipYaw, 0.0f));
    }

    CameraMode = EArkCameraMode::OrbitBody;
    OrbitFocus = CurrentBodyOrbitCenter;
    ComputeBodyOrbitLimits(MinOrbitDistance, MaxOrbitDistance);
    const FRotator OutRot = ApproachDir.Rotation();
    OrbitDistance = TargetOrbitDistance = FMath::Clamp(InitialDistCm, MinOrbitDistance, MaxOrbitDistance);
    OrbitYaw = TargetOrbitYaw = OutRot.Yaw;
    OrbitPitch = TargetOrbitPitch = FMath::Clamp(-OutRot.Pitch - 2.0f, -82.0f, 82.0f);

    ExposureEV = 0.22f;
    DefaultExposureEV = ExposureEV;
    UpdateActiveBodyIsolation();
    if (HasRegionView()) FocalLengthMm = FocalMmFromFov(DefaultFOVDeg);
    ApplyOpticsSettings();
    UpdateOrbitCamera(1.0f);
    UpdateSkyDomeTransform();
    CaptureInitialViewSnapshot();
    ShowToast(FString::Printf(TEXT("★ 已跃迁至 %s · %s"), *Telemetry.ActiveExtragalacticName, *Telemetry.ActiveExtragalacticFact), true, 4.2f);
}

void AArkCameraPawn::StepExtragalacticBody(int32 Delta)
{
    if (CurrentSector != EArkSectorKind::Extragalactic_Cruise)
    {
        return;
    }
    const int32 CurIdx = static_cast<int32>(ActiveExtragalacticBody);
    const int32 NextIdx = ((CurIdx + Delta) % 8 + 8) % 8;
    WarpToExtragalacticBody(static_cast<EArkExtragalacticBody>(NextIdx));
}

void AArkCameraPawn::ConfigureForCurrentSector()
{
    LeaveDeepTour();
    TourState = EArkLocalTour::Inactive;
    TourProgress = 0.0f;
    const FString MapName = GetWorld() ? GetWorld()->GetMapName() : FString();
    CurrentSector = UArkSurveySubsystem::DetectSectorFromMapName(MapName);
    Telemetry = FArkSurveyTelemetry();
    Telemetry.Sector = CurrentSector;
    Telemetry.SectorTitle = UArkSurveySubsystem::GetDisplayNameForSector(CurrentSector);

    Waveband = EArkWaveband::Visible;
    StarfieldBrightness = 0.52f;
    FlightVelocity = FVector::ZeroVector;
    MoveStick = FVector2D::ZeroVector;
    AltitudeAxis = 0.0f;
    bProbeLightOn = false;
    SectorOriginCenter = FVector::ZeroVector;
    SectorOuterRadiusCm = 3500000.0f;

    if (AActor* SkyLightActor = UGameplayStatics::GetActorOfClass(GetWorld(), ASkyLight::StaticClass()))
    {
        if (USkyLightComponent* SkyLightComp = SkyLightActor->FindComponentByClass<USkyLightComponent>())
        {
            SkyLightComp->RecaptureSky();
        }
    }

    switch (CurrentSector)
    {
    case EArkSectorKind::Mooring_E04:
        BindMoonshipHierarchy();
        ResetMoonshipTransform();
        CameraMode = EArkCameraMode::OrbitInspect;
        ShipLocalFocusOffset = HullBeamCm > 0.0f ? FVector(0.0f, 0.0f, 700.0f) : FVector(0.0f, -2800.0f, 2000.0f);
        OrbitFocus = ShipLocation + ShipLocalFocusOffset;
        OrbitDistance = TargetOrbitDistance = HullBeamCm > 0.0f ? HullBeamCm * 1.95f : 139000.0f;
        MinOrbitDistance = 100.0f;
        MaxOrbitDistance = 5000000000.0f;
        // 从右前舷进场，首次进入母港时能同时看见紫色主镜和舰首扫描口。
        OrbitYaw = TargetOrbitYaw = HullBeamCm > 0.0f ? -48.0f : 66.0f;
        OrbitPitch = TargetOrbitPitch = HullBeamCm > 0.0f ? -17.0f : -23.0f;
        DefaultFOVDeg = 46.0f;
        DefaultExposureEV = 0.55f;
        Telemetry.ObjectiveHint = TEXT("左手摇杆驾驶月舰 · 拖动转视角 · 无极放大缩小 · 一键还原初始视角");
        break;

    case EArkSectorKind::SolarSystem_Cruise:
        BindMoonshipHierarchy();
        DefaultFOVDeg = 46.0f;
        DefaultExposureEV = 0.25f;
        {
            EArkSolarBody StartBody = EArkSolarBody::S00_Overview;
            if (UGameInstance* GI = GetGameInstance())
            {
                if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                {
                    StartBody = Survey->GetPendingSolarBody();
                }
            }
            WarpToSolarBody(StartBody);
        }
        break;

    case EArkSectorKind::Galactic_Cruise:
        BindMoonshipHierarchy();
        DefaultFOVDeg = 46.0f;
        DefaultExposureEV = 0.20f;
        {
            EArkGalacticBody StartBody = EArkGalacticBody::G12_SgrA;
            if (UGameInstance* GI = GetGameInstance())
            {
                if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                {
                    StartBody = Survey->GetPendingGalacticBody();
                }
            }
            WarpToGalacticBody(StartBody);
        }
        break;

    case EArkSectorKind::Extragalactic_Cruise:
        BindMoonshipHierarchy();
        DefaultFOVDeg = 46.0f;
        DefaultExposureEV = 0.22f;
        {
            EArkExtragalacticBody StartBody = EArkExtragalacticBody::X01_Andromeda;
            if (UGameInstance* GI = GetGameInstance())
            {
                if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                {
                    StartBody = Survey->GetPendingExtragalacticBody();
                }
            }
            WarpToExtragalacticBody(StartBody);
        }
        break;

    case EArkSectorKind::LunarRidge_E06:
        CameraMode = EArkCameraMode::ProbeFlight;
        ProbeCollisionRadiusCm = 100.0f;
        DefaultFOVDeg = 30.0f;
        DefaultExposureEV = 0.75f;
        if (AActor* StartCam = E06CoveredCamera.Get())
        {
            SetActorLocationAndRotation(StartCam->GetActorLocation(), StartCam->GetActorRotation());
            E06StartLocation = StartCam->GetActorLocation();
            FlightYaw = StartCam->GetActorRotation().Yaw;
            FlightPitch = StartCam->GetActorRotation().Pitch;
            if (UCameraComponent* CamComp = StartCam->FindComponentByClass<UCameraComponent>())
            {
                DefaultFOVDeg = CamComp->FieldOfView;
            }
        }
        {
            bool bInFrame = false, bClear = false;
            int32 RidgeHits = 0;
            EvaluateE06EarthDisc(bInFrame, bClear, RidgeHits);
            Telemetry.bE06StartedOccluded = (RidgeHits > 0);
        }
        Telemetry.ObjectiveHint = TEXT("左手摇杆沿岩棱横移，看到完整地球后按「拍摄取证」");
        break;

    case EArkSectorKind::SaturnIce_K09:
        CameraMode = EArkCameraMode::ProbeFlight;
        ProbeCollisionRadiusCm = 100.0f;
        DefaultFOVDeg = 66.0f;
        DefaultExposureEV = 0.0f;
        bProbeLightOn = true;
        if (AActor* StartCam = K09ApproachCamera.Get())
        {
            SetActorLocationAndRotation(StartCam->GetActorLocation(), StartCam->GetActorRotation());
            FlightYaw = StartCam->GetActorRotation().Yaw;
            FlightPitch = StartCam->GetActorRotation().Pitch;
        }
        Telemetry.ObjectiveHint = TEXT("左手摇杆依次穿过冰门，在主裂缝外对准断面「拍摄取证」");
        break;

    case EArkSectorKind::TitanRadar_S15:
        CameraMode = EArkCameraMode::ProbeFlight;
        ProbeCollisionRadiusCm = 300.0f;
        DefaultFOVDeg = 58.0f;
        DefaultExposureEV = 0.20f;
        S15CurrentHazeOpacity = 0.94f;
        S15CurrentRadarVis = 0.0f;
        if (AActor* StartCam = S15DefaultCamera.Get())
        {
            SetActorLocationAndRotation(StartCam->GetActorLocation(), StartCam->GetActorRotation());
            FlightYaw = StartCam->GetActorRotation().Yaw;
            FlightPitch = StartCam->GetActorRotation().Pitch;
        }
        UpdateS15RadarMaterials(1.0f);
        Telemetry.ObjectiveHint = TEXT("当前为可见光厚霾 · 切至「雷达(SAR)」并调曝光 [-0.6~+0.9] 穿透显影丽姬亚海");
        break;

    case EArkSectorKind::OrionRelay_G04:
        CameraMode = EArkCameraMode::ProbeFlight;
        ProbeCollisionRadiusCm = 120.0f;
        DefaultFOVDeg = 62.0f;
        DefaultExposureEV = 0.35f;
        ClearG04RelayBeacons();
        if (AActor* StartCam = G04DefaultCamera.Get())
        {
            SetActorLocationAndRotation(StartCam->GetActorLocation(), StartCam->GetActorRotation());
            FlightYaw = StartCam->GetActorRotation().Yaw;
            FlightPitch = StartCam->GetActorRotation().Pitch;
        }
        RecomputeG04RelayGraph();
        Telemetry.ObjectiveHint = TEXT("暗尘脊阻断直射 · 绕尘墙外侧投放 3 枚中继航标打通蓝→金航路");
        break;

    case EArkSectorKind::Lensing_X09:
        CameraMode = EArkCameraMode::ProbeFlight;
        DefaultFOVDeg = 24.0f;
        DefaultExposureEV = 0.15f;
        ClearX09ArcSelection();
        if (AActor* StartCam = X09DefaultCamera.Get())
        {
            X09BaseCamLocation = StartCam->GetActorLocation();
            SetActorLocationAndRotation(X09BaseCamLocation, StartCam->GetActorRotation());
            FlightYaw = StartCam->GetActorRotation().Yaw;
            FlightPitch = StartCam->GetActorRotation().Pitch;
        }
        Telemetry.ObjectiveHint = TEXT("轻点或瞄准弧像核对 NIRISS 光谱，配对两条同源透镜弧（A+B）后按「拍摄取证」");
        break;

    case EArkSectorKind::RigCheck_V7:
        CameraMode = EArkCameraMode::OrbitInspect;
        Tags.AddUnique(TEXT("RigCheckCamera"));
        OrbitFocus = FVector(0.0f, 0.0f, 0.0f);
        OrbitDistance = TargetOrbitDistance = 1320.0f;
        MinOrbitDistance = 100.0f;
        MaxOrbitDistance = 5000000000.0f;
        OrbitYaw = TargetOrbitYaw = 180.0f;
        OrbitPitch = TargetOrbitPitch = 0.0f;
        DefaultFOVDeg = 41.0f;
        DefaultExposureEV = 0.35f;
        Telemetry.ObjectiveHint = TEXT("V7 喷瓣/推杆/反推门 LOD0·1·2 实时演示 · 拖动旋转 · 无极放大缩小");
        break;

    default:
        CameraMode = EArkCameraMode::OrbitInspect;
        OrbitFocus = FVector::ZeroVector;
        OrbitDistance = TargetOrbitDistance = 5000.0f;
        DefaultFOVDeg = 50.0f;
        DefaultExposureEV = 0.4f;
        break;
    }

    FocalLengthMm = FocalMmFromFov(DefaultFOVDeg);
    ExposureEV = DefaultExposureEV;
    ProbeSpotLight->SetVisibility(bProbeLightOn);

    if (CurrentSector != EArkSectorKind::SolarSystem_Cruise
        && CurrentSector != EArkSectorKind::Galactic_Cruise
        && CurrentSector != EArkSectorKind::Extragalactic_Cruise)
    {
        if (CameraMode == EArkCameraMode::OrbitInspect)
        {
            UpdateOrbitCamera(1.0f);
        }
        CaptureInitialViewSnapshot();
    }
    UpdateSkyDomeTransform();
    SetHabitatLightIntensity(HabitatLightIntensity);
    ApplyOpticsSettings();
}

void AArkCameraPawn::ShowBoundaryWarning(const FString& Message)
{
    if (BoundaryWarningCooldown <= 0.0f)
    {
        ShowToast(Message, false, 2.4f);
        BoundaryWarningCooldown = 2.6f;
    }
}

bool AArkCameraPawn::SweepMoonshipHull(
    const FVector& FromLoc,
    const FVector& ToLoc,
    float YawDeg,
    float& OutHitTime,
    FVector& OutHitNormal) const
{
    OutHitTime = 1.0f;
    OutHitNormal = FVector::UpVector;
    UWorld* World = GetWorld();
    if (!World || FromLoc.Equals(ToLoc, 0.05f) || CurrentSector != EArkSectorKind::Mooring_E04)
    {
        return false;
    }

    FComponentQueryParams Params(SCENE_QUERY_STAT(ArkMoonshipHullSweep), this);
    for (const TWeakObjectPtr<AActor>& ShipPart : MoonshipActors)
    {
        if (ShipPart.IsValid()) Params.AddIgnoredActor(ShipPart.Get());
    }
    if (MoonshipPivotActor) Params.AddIgnoredActor(MoonshipPivotActor);

    const FQuat ShipQuat = FRotator(0.0f, YawDeg, 0.0f).Quaternion();
    bool bAnyHit = false;
    if (!HullCollisionParts.IsEmpty())
    {
        // 层界的宽扁船壳与外舷气闸共用泊位验收过的凸包，各分件以舰体原点导出。
        TArray<FHitResult> Hits;
        for (const auto& Part : HullCollisionParts)
        {
            if (!Part.IsValid() || !World->ComponentSweepMultiByChannel(Hits, Part.Get(), FromLoc, ToLoc, ShipQuat, ECC_WorldStatic, Params)) continue;
            for (const FHitResult& Hit : Hits)
            {
                if (Hit.bBlockingHit && Hit.Time < OutHitTime)
                {
                    OutHitTime = Hit.Time;
                    OutHitNormal = Hit.ImpactNormal.GetSafeNormal();
                    bAnyHit = true;
                }
            }
        }
        return bAnyHit;
    }
    for (const FArkHullSphere& Sphere : V7CrescentHullSpheres)
    {
        const FVector WorldOffset = ShipQuat.RotateVector(Sphere.LocalOffsetCm);
        FHitResult Hit;
        const FCollisionShape Shape = FCollisionShape::MakeSphere(Sphere.RadiusCm);
        if (World->SweepSingleByChannel(Hit, FromLoc + WorldOffset, ToLoc + WorldOffset, FQuat::Identity, ECC_WorldStatic, Shape, Params))
        {
            if (Hit.Time < OutHitTime)
            {
                OutHitTime = Hit.Time;
                OutHitNormal = Hit.ImpactNormal.GetSafeNormal();
                bAnyHit = true;
            }
        }
    }
    return bAnyHit;
}

bool AArkCameraPawn::IsMoonshipHullOverlapping(const FVector& TestLoc, float YawDeg) const
{
    UWorld* World = GetWorld();
    if (!World || CurrentSector != EArkSectorKind::Mooring_E04)
    {
        return false;
    }

    FComponentQueryParams Params(SCENE_QUERY_STAT(ArkMoonshipHullOverlap), this);
    for (const TWeakObjectPtr<AActor>& ShipPart : MoonshipActors)
    {
        if (ShipPart.IsValid()) Params.AddIgnoredActor(ShipPart.Get());
    }
    if (MoonshipPivotActor) Params.AddIgnoredActor(MoonshipPivotActor);

    const FQuat ShipQuat = FRotator(0.0f, YawDeg, 0.0f).Quaternion();
    if (!HullCollisionParts.IsEmpty())
    {
        TArray<FOverlapResult> Overlaps;
        for (const auto& Part : HullCollisionParts)
        {
            if (Part.IsValid() && World->ComponentOverlapMultiByChannel(Overlaps, Part.Get(), TestLoc, ShipQuat, ECC_WorldStatic, Params)) return true;
        }
        return false;
    }
    for (const FArkHullSphere& Sphere : V7CrescentHullSpheres)
    {
        const FVector Center = TestLoc + ShipQuat.RotateVector(Sphere.LocalOffsetCm);
        if (World->OverlapBlockingTestByChannel(Center, FQuat::Identity, ECC_WorldStatic, FCollisionShape::MakeSphere(Sphere.RadiusCm), Params))
        {
            return true;
        }
    }
    return false;
}

FVector AArkCameraPawn::ClampToOrbitalEnvelope(
    const FVector& Pos,
    float ClearanceCm,
    FVector& InOutVelocity,
    bool& OutHitAtmos,
    bool& OutHitOuter)
{
    OutHitAtmos = false;
    OutHitOuter = false;
    FVector Result = Pos;

    if (bHasOrbitalEarth)
    {
        const FVector FromBody = Result - OrbitalEarthCenter;
        const float Dist = FromBody.Size();
        const FVector RadialDir = (Dist > 1.0f) ? (FromBody / Dist) : FVector(-1.0f, 0.0f, 0.0f);
        const float MinDist = OrbitalEarthRadiusCm + ClearanceCm;
        const float SoftDist = MinDist + (E04ShipAtmosSoftBufferCm - E04ShipAtmosMinAltitudeCm);

        if (Dist < SoftDist)
        {
            const float InwardSpeed = -FVector::DotProduct(InOutVelocity, RadialDir);
            if (InwardSpeed > 0.0f)
            {
                const float Alpha = FMath::Clamp((Dist - MinDist) / FMath::Max(1.0f, SoftDist - MinDist), 0.0f, 1.0f);
                InOutVelocity += RadialDir * (InwardSpeed * (1.0f - Alpha));
            }
        }
        if (Dist < MinDist)
        {
            Result = OrbitalEarthCenter + RadialDir * MinDist;
            const float InwardSpeed = -FVector::DotProduct(InOutVelocity, RadialDir);
            if (InwardSpeed > 0.0f)
            {
                InOutVelocity += RadialDir * InwardSpeed;
            }
            OutHitAtmos = true;
        }
    }

    const FVector FromSector = Result - SectorOriginCenter;
    const float DistFromSector = FromSector.Size();
    if (DistFromSector > SectorOuterRadiusCm)
    {
        const FVector OutDir = FromSector / DistFromSector;
        Result = SectorOriginCenter + OutDir * SectorOuterRadiusCm;
        const float OutSpeed = FVector::DotProduct(InOutVelocity, OutDir);
        if (OutSpeed > 0.0f)
        {
            InOutVelocity -= OutDir * OutSpeed;
        }
        OutHitOuter = true;
    }
    return Result;
}

float AArkCameraPawn::GetHullYaw(const FVector& Direction)
{
    // 导入 UE 后舰首沿局部负 Y，三台尾机沿正 Y。
    return FRotator::NormalizeAxis(Direction.Rotation().Yaw + 90.0f);
}

void AArkCameraPawn::UpdateDriveGlow(float DeltaSeconds)
{
    if (!DriveCoreMaterial) return;
    const float Thrust = IsLocalTourCruising() ? 1.0f : FMath::Clamp(ShipVelocity.Size() / 34000.0, 0.0, 1.0);
    const float Target = CruiseEmission * FMath::Lerp(0.22f, 1.0f, Thrust);
    if (FMath::IsNearlyEqual(DriveEmission, Target, 0.001f)) return;
    DriveEmission = FMath::FInterpTo(DriveEmission, Target, DeltaSeconds, 3.5f);
    DriveCoreMaterial->SetScalarParameterValue(TEXT("EmissiveStrength"), DriveEmission);
}

void AArkCameraPawn::UpdateMoonshipFlight(float DeltaSeconds)
{
    if (!MoonshipPivotActor)
    {
        return;
    }

    const FRotator CamLookRot = GetActorRotation();
    const FRotator FlatCamYaw(0.0f, CamLookRot.Yaw, 0.0f);
    const FVector CamForward = FRotationMatrix(FlatCamYaw).GetUnitAxis(EAxis::X);
    const FVector CamRight = FRotationMatrix(FlatCamYaw).GetUnitAxis(EAxis::Y);

    const float BaseSpeedCm = FMath::GetMappedRangeValueClamped(
        FVector2D(25000.0f, 220000.0f), FVector2D(6500.0f, 34000.0f), OrbitDistance);
    const float DistRef = (CurrentSector == EArkSectorKind::Mooring_E04)
        ? ShipLocation.Size()
        : (bHasOrbitalEarth
            ? FMath::Max(0.0f, FVector::Dist(ShipLocation, OrbitalEarthCenter) - OrbitalEarthRadiusCm)
            : FVector::Dist(ShipLocation, SectorOriginCenter));
    const float OrbitalBoost = (CurrentSector == EArkSectorKind::SolarSystem_Cruise
        || CurrentSector == EArkSectorKind::Galactic_Cruise
        || CurrentSector == EArkSectorKind::Extragalactic_Cruise)
        ? FMath::GetMappedRangeValueClamped(FVector2D(350000.0f, 2000000.0f), FVector2D(1.8f, 6.2f), DistRef)
        : FMath::GetMappedRangeValueClamped(FVector2D(80000.0f, 350000.0f), FVector2D(1.0f, 3.4f), DistRef);
    const float MaxSpeedCm = BaseSpeedCm * OrbitalBoost;

    const FVector MoveDir = (CamForward * MoveStick.Y) + (CamRight * MoveStick.X) + (FVector::UpVector * AltitudeAxis * 0.65f);
    const FVector DesiredVel = MoveDir.GetClampedToMaxSize(1.0f) * MaxSpeedCm;
    const float InterpRate = DesiredVel.IsNearlyZero() ? 4.8f : 3.4f;
    ShipVelocity = FMath::VInterpTo(ShipVelocity, DesiredVel, DeltaSeconds, InterpRate);

    if (!ShipVelocity.IsNearlyZero(1.0f))
    {
        const FVector StartLoc = ShipLocation;
        const FVector Delta = ShipVelocity * DeltaSeconds;
        FVector NextLoc = StartLoc + Delta;

        float HitTime = 1.0f;
        FVector HitNormal = FVector::UpVector;
        if (SweepMoonshipHull(StartLoc, NextLoc, ShipYaw, HitTime, HitNormal))
        {
            const FVector SafeLoc = StartLoc + Delta * FMath::Max(0.0f, HitTime - 0.025f);
            const FVector Remaining = NextLoc - SafeLoc;
            const FVector Slide = FVector::VectorPlaneProject(Remaining, HitNormal);
            float SlideHitTime = 1.0f;
            FVector SlideNormal = FVector::UpVector;
            if (!Slide.IsNearlyZero(0.5f) && !SweepMoonshipHull(SafeLoc, SafeLoc + Slide, ShipYaw, SlideHitTime, SlideNormal))
            {
                NextLoc = SafeLoc + Slide;
            }
            else
            {
                NextLoc = SafeLoc;
            }
            const float Inward = FVector::DotProduct(ShipVelocity, HitNormal);
            if (Inward < 0.0f) ShipVelocity -= HitNormal * Inward;
            ShowBoundaryWarning(TEXT("舰体接近障碍物，已自动避让"));
        }

        bool bHitAtmos = false, bHitOuter = false;
        NextLoc = ClampToOrbitalEnvelope(NextLoc, E04ShipAtmosMinAltitudeCm, ShipVelocity, bHitAtmos, bHitOuter);
        if (bHitAtmos)
        {
            ShowBoundaryWarning(TEXT("已达天体大气/热防护下限（轨高 3.5 km）· 沿切线轨道掠飞"));
        }
        else if (bHitOuter)
        {
            ShowBoundaryWarning(TEXT("已达当前天体空域边界 · 可点上方行星栏或「★ 星图」一键跃迁"));
        }

        ShipLocation = NextLoc;

        const FVector FlatVel(ShipVelocity.X, ShipVelocity.Y, 0.0f);
        if (FlatVel.SizeSquared() > 160000.0f && MoveStick.Y > -0.35f)
        {
            ShipTargetYaw = GetHullYaw(FlatVel);
        }
    }

    const float TargetBank = FMath::Clamp(MoveStick.X * 4.5f, -4.5f, 4.5f);
    ShipRollBank = FMath::FInterpTo(ShipRollBank, TargetBank, DeltaSeconds, 4.5f);

    const float CandidateYaw = FMath::RInterpTo(FRotator(0.0f, ShipYaw, 0.0f), FRotator(0.0f, ShipTargetYaw, 0.0f), DeltaSeconds, 1.8f).Yaw;
    if (FMath::Abs(FMath::FindDeltaAngleDegrees(ShipYaw, CandidateYaw)) > 0.02f)
    {
        if (!IsMoonshipHullOverlapping(ShipLocation, CandidateYaw))
        {
            ShipYaw = CandidateYaw;
        }
    }

    MoonshipPivotActor->SetActorLocationAndRotation(ShipLocation, FRotator(0.0f, ShipYaw, ShipRollBank));

    const FVector DesiredFocus = ShipLocation + FRotator(0.0f, ShipYaw, 0.0f).RotateVector(ShipLocalFocusOffset);
    OrbitFocus = FMath::VInterpTo(OrbitFocus, DesiredFocus, DeltaSeconds, 9.0f);
}

void AArkCameraPawn::UpdateOrbitCamera(float DeltaSeconds)
{
    const float InterpSpeed = 12.0f;
    OrbitYaw = FMath::FInterpTo(OrbitYaw, TargetOrbitYaw, DeltaSeconds, InterpSpeed);
    OrbitPitch = FMath::FInterpTo(OrbitPitch, TargetOrbitPitch, DeltaSeconds, InterpSpeed);
    // 局部星云需要留出从广域转入观测区的时间，拖动旋转仍然即时跟手。
    OrbitDistance = FMath::FInterpTo(OrbitDistance, TargetOrbitDistance, DeltaSeconds, HasRegionView() ? 3.6f : InterpSpeed);
    if (RegionVolume) UpdateRegionView(DeltaSeconds);

    const float YawRad = FMath::DegreesToRadians(OrbitYaw);
    const float PitchRad = FMath::DegreesToRadians(OrbitPitch);
    const float CosPitch = FMath::Cos(PitchRad);

    const FVector UnitDir(
        FMath::Cos(YawRad) * CosPitch,
        FMath::Sin(YawRad) * CosPitch,
        -FMath::Sin(PitchRad)
    );

    float EffectiveDist = OrbitDistance;
    FVector NewLocation = OrbitFocus + UnitDir * EffectiveDist;

    if ((CurrentSector == EArkSectorKind::Mooring_E04
        || CurrentSector == EArkSectorKind::SolarSystem_Cruise
        || CurrentSector == EArkSectorKind::Galactic_Cruise
        || CurrentSector == EArkSectorKind::Extragalactic_Cruise) && GetWorld())
    {
        if (CurrentSector == EArkSectorKind::Mooring_E04 && CameraMode == EArkCameraMode::OrbitInspect)
        {
            FCollisionQueryParams CamParams(SCENE_QUERY_STAT(ArkOrbitCamClearance), false, this);
            const FCollisionShape CamSphere = FCollisionShape::MakeSphere(2200.0f);
            for (int32 Step = 0; Step < 8; ++Step)
            {
                if (!GetWorld()->OverlapBlockingTestByChannel(NewLocation, FQuat::Identity, ECC_WorldStatic, CamSphere, CamParams))
                {
                    break;
                }
                EffectiveDist = FMath::Min(MaxOrbitDistance, EffectiveDist + 3200.0f);
                NewLocation = OrbitFocus + UnitDir * EffectiveDist;
            }
        }

        // 锁船视角绕舰体而非绕球心，另行保护镜头与地表的间距。
        if (bHasOrbitalEarth && CameraMode == EArkCameraMode::OrbitInspect)
        {
            const FVector FromBody = NewLocation - OrbitalEarthCenter;
            const float Dist = FromBody.Size();
            const float MinCamDist = OrbitalEarthRadiusCm + E04CameraAtmosMinAltitudeCm;
            if (Dist < MinCamDist && Dist > 1.0f)
            {
                NewLocation = OrbitalEarthCenter + (FromBody / Dist) * MinCamDist;
            }
        }
    }

    FRotator LookRot = (OrbitFocus - NewLocation).Rotation();
    if (CameraMode == EArkCameraMode::OrbitBody && CurrentSector == EArkSectorKind::SolarSystem_Cruise
        && ActiveSolarBody != EArkSolarBody::S00_Overview && CurrentBodyOrbitRadiusCm > 0.0f)
    {
        // 从全盘向近轨过渡时逐渐抬头，保留弧形地平线和远处的星空。
        const float Range = EffectiveDist / CurrentBodyOrbitRadiusCm;
        const float Approach = 1.0f - FMath::SmoothStep(2.0f, 3.35f, Range);
        LookRot.Pitch += 23.0f * Approach;
    }
    SetActorLocationAndRotation(NewLocation, FRotator(LookRot.Pitch, LookRot.Yaw, 0.0f));
}

void AArkCameraPawn::UpdateProbeFlight(float DeltaSeconds)
{
    // P5 SMACS 0723 深场望远镜模式：平滑平移视场与缩放焦距，不飞离深场焦面
    if (CurrentSector == EArkSectorKind::Lensing_X09)
    {
        FlightYaw = FMath::Clamp(FlightYaw, -108.0f, -72.0f);
        FlightPitch = FMath::Clamp(FlightPitch, -18.0f, 18.0f);
        SetActorRotation(FRotator(FlightPitch, FlightYaw, 0.0f));
        const float PanSpeedCm = FMath::GetMappedRangeValueClamped(FVector2D(20.0f, 200.0f), FVector2D(4200.0f, 950.0f), FocalLengthMm);
        const FVector Right = GetActorRightVector();
        const FVector Up = FVector::UpVector;
        const FVector DesiredVel = (Right * MoveStick.X + Up * MoveStick.Y) * PanSpeedCm;
        FlightVelocity = FMath::VInterpTo(FlightVelocity, DesiredVel, DeltaSeconds, 7.0f);
        FVector NextPos = GetActorLocation() + FlightVelocity * DeltaSeconds;
        NextPos.X = FMath::Clamp(NextPos.X, X09BaseCamLocation.X - 5500.0f, X09BaseCamLocation.X + 5500.0f);
        NextPos.Y = X09BaseCamLocation.Y;
        NextPos.Z = FMath::Clamp(NextPos.Z, X09BaseCamLocation.Z - 5500.0f, X09BaseCamLocation.Z + 5500.0f);
        SetActorLocation(NextPos);
        return;
    }

    float MaxSpeedCm = 280.0f;
    if (CurrentSector == EArkSectorKind::Mooring_E04
        || CurrentSector == EArkSectorKind::SolarSystem_Cruise
        || CurrentSector == EArkSectorKind::Galactic_Cruise
        || CurrentSector == EArkSectorKind::Extragalactic_Cruise)
    {
        const float DistToShip = FVector::Dist(GetActorLocation(), ShipLocation);
        const float UpperSpeedCm = (CurrentSector == EArkSectorKind::Galactic_Cruise && ActiveGalacticBody == EArkGalacticBody::G02_Sirius)
            ? 240000.0f
            : 65000.0f;
        MaxSpeedCm = FMath::GetMappedRangeValueClamped(FVector2D(15000.0f, 220000.0f), FVector2D(5000.0f, UpperSpeedCm), DistToShip);
    }
    else if (CurrentSector == EArkSectorKind::LunarRidge_E06)
    {
        MaxSpeedCm = 210.0f;
    }
    else if (CurrentSector == EArkSectorKind::SaturnIce_K09)
    {
        float DistToStation = 999.0f;
        if (AActor* Station = K09PhotoStationActor.Get())
        {
            DistToStation = FVector::Dist(GetActorLocation(), Station->GetActorLocation());
        }
        MaxSpeedCm = FMath::GetMappedRangeValueClamped(FVector2D(180.0f, 800.0f), FVector2D(120.0f, 340.0f), DistToStation);
    }
    else if (CurrentSector == EArkSectorKind::TitanRadar_S15)
    {
        MaxSpeedCm = 42000.0f;
    }
    else if (CurrentSector == EArkSectorKind::OrionRelay_G04)
    {
        MaxSpeedCm = 950.0f;
    }
    else if (CurrentSector == EArkSectorKind::RigCheck_V7)
    {
        MaxSpeedCm = 600.0f;
    }

    SetActorRotation(FRotator(FlightPitch, FlightYaw, 0.0f));

    const FRotator FlatYawRot(0.0f, FlightYaw, 0.0f);
    const FVector Forward = FRotationMatrix(FlatYawRot).GetUnitAxis(EAxis::X);
    const FVector Right = FRotationMatrix(FlatYawRot).GetUnitAxis(EAxis::Y);
    const FVector DesiredDir = (Forward * MoveStick.Y) + (Right * MoveStick.X) + (FVector::UpVector * AltitudeAxis);
    const FVector DesiredVel = DesiredDir.GetClampedToMaxSize(1.0f) * MaxSpeedCm;

    const float AccelRate = DesiredVel.IsNearlyZero() ? 7.5f : 6.0f;
    FlightVelocity = FMath::VInterpTo(FlightVelocity, DesiredVel, DeltaSeconds, AccelRate);

    if (!FlightVelocity.IsNearlyZero(0.5f))
    {
        const FVector Start = GetActorLocation();
        const FVector Delta = FlightVelocity * DeltaSeconds;
        FVector End = Start + Delta;

        if (CurrentSector == EArkSectorKind::Mooring_E04 || CurrentSector == EArkSectorKind::LunarRidge_E06 || CurrentSector == EArkSectorKind::SaturnIce_K09)
        {
            FHitResult Hit;
            FCollisionQueryParams Params(SCENE_QUERY_STAT(ArkProbeSweep), false, this);
            const float SweepRadius = (CurrentSector == EArkSectorKind::Mooring_E04) ? 500.0f : ProbeCollisionRadiusCm;
            const FCollisionShape Sphere = FCollisionShape::MakeSphere(SweepRadius);
            const bool bHit = (CurrentSector == EArkSectorKind::Mooring_E04)
                ? GetWorld()->SweepSingleByChannel(Hit, Start, End, FQuat::Identity, ECC_WorldStatic, Sphere, Params)
                : GetWorld()->SweepSingleByProfile(Hit, Start, End, FQuat::Identity, TEXT("Pawn"), Sphere, Params);
            if (bHit)
            {
                const FVector SafePos = Start + Delta * FMath::Max(0.0f, Hit.Time - 0.02f);
                const FVector Remaining = End - SafePos;
                const FVector Slide = FVector::VectorPlaneProject(Remaining, Hit.ImpactNormal);
                FHitResult SlideHit;
                const bool bSlideBlocked = (CurrentSector == EArkSectorKind::Mooring_E04)
                    ? GetWorld()->SweepSingleByChannel(SlideHit, SafePos, SafePos + Slide, FQuat::Identity, ECC_WorldStatic, Sphere, Params)
                    : GetWorld()->SweepSingleByProfile(SlideHit, SafePos, SafePos + Slide, FQuat::Identity, TEXT("Pawn"), Sphere, Params);
                End = bSlideBlocked ? SafePos : (SafePos + Slide);
                if (bSlideBlocked)
                {
                    FlightVelocity = FVector::VectorPlaneProject(FlightVelocity, Hit.ImpactNormal) * 0.4f;
                }
            }
        }

        if (CurrentSector == EArkSectorKind::Mooring_E04
            || CurrentSector == EArkSectorKind::SolarSystem_Cruise
            || CurrentSector == EArkSectorKind::Galactic_Cruise
            || CurrentSector == EArkSectorKind::Extragalactic_Cruise)
        {
            bool bHitAtmos = false, bHitOuter = false;
            End = ClampToOrbitalEnvelope(End, E04CameraAtmosMinAltitudeCm, FlightVelocity, bHitAtmos, bHitOuter);
            if (bHitAtmos) ShowBoundaryWarning(TEXT("自由镜头已达天体大气上界 · 沿切线滑行"));
        }
        else if (CurrentSector == EArkSectorKind::SaturnIce_K09)
        {
            const FVector FromIce = End - K09SectorCenter;
            if (FromIce.Size() > K09OuterSectorRadiusCm)
            {
                End = K09SectorCenter + FromIce.GetSafeNormal() * K09OuterSectorRadiusCm;
                ShowBoundaryWarning(TEXT("已达 K09 裂冰勘察区边界（120 m）"));
            }
        }
        else if (CurrentSector == EArkSectorKind::TitanRadar_S15)
        {
            End.X = FMath::Clamp(End.X, -280000.0f, 280000.0f);
            End.Y = FMath::Clamp(End.Y, -340000.0f, 260000.0f);
            End.Z = FMath::Clamp(End.Z, 45000.0f, 420000.0f);
        }
        else if (CurrentSector == EArkSectorKind::OrionRelay_G04)
        {
            const FVector Center(4800.0f, 1400.0f, 500.0f);
            const FVector Diff = End - Center;
            if (Diff.Size() > 5500.0f)
            {
                End = Center + Diff.GetSafeNormal() * 5500.0f;
                ShowBoundaryWarning(TEXT("已达 M42 暗尘脊中继作业区边界"));
            }
        }

        SetActorLocation(End);
    }
}

void AArkCameraPawn::UpdateS15RadarMaterials(float DeltaSeconds)
{
    const bool bIsRadar = (Waveband == EArkWaveband::Radar);
    const float TargetHaze = bIsRadar ? 0.04f : 0.94f;
    const float TargetRadar = bIsRadar ? 1.0f : 0.0f;
    S15CurrentHazeOpacity = FMath::FInterpTo(S15CurrentHazeOpacity, TargetHaze, DeltaSeconds, 5.5f);
    S15CurrentRadarVis = FMath::FInterpTo(S15CurrentRadarVis, TargetRadar, DeltaSeconds, 5.5f);

    const float Gain = FMath::Clamp(FMath::Pow(2.0f, ExposureEV) * 1.12f, 0.14f, 3.6f);
    if (K25RadarDynamicMat)
    {
        K25RadarDynamicMat->SetScalarParameterValue(TEXT("RadarVisibility"), S15CurrentRadarVis);
        K25RadarDynamicMat->SetScalarParameterValue(TEXT("RadarGain"), Gain);
    }
    for (UMaterialInstanceDynamic* HazeMat : K25HazeDynamicMats)
    {
        if (HazeMat)
        {
            HazeMat->SetScalarParameterValue(TEXT("HazeOpacity"), S15CurrentHazeOpacity);
        }
    }
}

bool AArkCameraPawn::EvaluateS15LakeInFrame() const
{
    if (!ViewCamera || K25LakeAnchors.Num() == 0)
    {
        return false;
    }
    FMinimalViewInfo ViewInfo;
    ViewCamera->GetCameraView(0.0f, ViewInfo);
    if (APlayerController* PC = Cast<APlayerController>(GetController()))
    {
        int32 W = 0, H = 0;
        PC->GetViewportSize(W, H);
        if (W > 0 && H > 0) ViewInfo.AspectRatio = static_cast<float>(W) / static_cast<float>(H);
    }
    FMatrix V, P, VP;
    UGameplayStatics::GetViewProjectionMatrix(ViewInfo, V, P, VP);

    int32 InFrameCount = 0;
    bool bCenterInFrame = false;
    for (const TWeakObjectPtr<AActor>& WeakA : K25LakeAnchors)
    {
        AActor* A = WeakA.Get();
        if (!A) continue;
        const FPlane Proj = VP.TransformFVector4(FVector4(A->GetActorLocation(), 1.0f));
        if (Proj.W > 0.0f)
        {
            const float X = Proj.X / Proj.W;
            const float Y = Proj.Y / Proj.W;
            if (FMath::Abs(X) <= SafeNdcLimit && FMath::Abs(Y) <= SafeNdcLimit)
            {
                ++InFrameCount;
                if (A->ActorHasTag(TEXT("K25_LakeCenter")))
                {
                    bCenterInFrame = true;
                }
            }
        }
    }
    return bCenterInFrame && (InFrameCount >= 2);
}

void AArkCameraPawn::ClearG04VisualLinks()
{
    for (AActor* Beam : G04LinkBeamActors)
    {
        if (IsValid(Beam)) Beam->Destroy();
    }
    G04LinkBeamActors.Reset();
}

void AArkCameraPawn::SpawnG04Beam(const FVector& A, const FVector& B, UMaterialInterface* Mat, float ThicknessCm)
{
    UWorld* World = GetWorld();
    if (!World || !Mat) return;
    UStaticMesh* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
    if (!CubeMesh) return;

    const FVector Mid = (A + B) * 0.5f;
    const float Len = FVector::Dist(A, B);
    if (Len < 1.0f) return;
    const FRotator Rot = (B - A).Rotation();

    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (AStaticMeshActor* Beam = World->SpawnActor<AStaticMeshActor>(Mid, Rot, SP))
    {
        UStaticMeshComponent* Comp = Beam->GetStaticMeshComponent();
        Comp->SetMobility(EComponentMobility::Movable);
        Comp->SetStaticMesh(CubeMesh);
        Comp->SetMaterial(0, Mat);
        Comp->SetCollisionProfileName(TEXT("NoCollision"));
        Comp->SetCastShadow(false);
        Beam->SetActorScale3D(FVector(Len / 100.0f, ThicknessCm / 100.0f, ThicknessCm / 100.0f));
        G04LinkBeamActors.Add(Beam);
    }
}

void AArkCameraPawn::DeployG04RelayBeacon()
{
    if (CurrentSector != EArkSectorKind::OrionRelay_G04 || !GetWorld())
    {
        return;
    }
    if (G04RelayPositions.Num() >= 3)
    {
        // 循环替换最早投放的 1 枚，保持单手零挫败微调
        G04RelayPositions.RemoveAt(0);
        if (G04RelayBeaconActors.Num() > 0)
        {
            if (IsValid(G04RelayBeaconActors[0])) G04RelayBeaconActors[0]->Destroy();
            G04RelayBeaconActors.RemoveAt(0);
        }
    }

    const FVector Pos = GetActorLocation() + GetActorForwardVector() * 180.0f;
    G04RelayPositions.Add(Pos);

    UStaticMesh* SphereMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    UMaterialInterface* NodeMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Voyage/G04/Materials/M_G04_RelayNode.M_G04_RelayNode"));
    if (SphereMesh && NodeMat)
    {
        FActorSpawnParameters SP;
        SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if (AStaticMeshActor* Node = GetWorld()->SpawnActor<AStaticMeshActor>(Pos, FRotator::ZeroRotator, SP))
        {
            UStaticMeshComponent* Comp = Node->GetStaticMeshComponent();
            Comp->SetMobility(EComponentMobility::Movable);
            Comp->SetStaticMesh(SphereMesh);
            Comp->SetMaterial(0, NodeMat);
            Comp->SetCollisionProfileName(TEXT("NoCollision"));
            Comp->SetCastShadow(false);
            Node->SetActorScale3D(FVector(1.25f));
            G04RelayBeaconActors.Add(Node);
        }
    }

    RecomputeG04RelayGraph();
    if (Telemetry.bG04Connected)
    {
        ShowToast(TEXT("★ 中继航路全线打通！对准航标网络按「拍摄取证」"), true, 3.6f);
    }
    else
    {
        ShowToast(FString::Printf(TEXT("已投放中继航标 %d/3 · 有效链路 %d 条"), G04RelayPositions.Num(), Telemetry.G04ValidEdgeCount), true, 2.2f);
    }
}

void AArkCameraPawn::UndoG04RelayBeacon()
{
    if (G04RelayPositions.Num() == 0)
    {
        ShowToast(TEXT("当前无可撤销航标"), false, 1.5f);
        return;
    }
    G04RelayPositions.Pop();
    if (G04RelayBeaconActors.Num() > 0)
    {
        AActor* Last = G04RelayBeaconActors.Pop();
        if (IsValid(Last)) Last->Destroy();
    }
    RecomputeG04RelayGraph();
    ShowToast(FString::Printf(TEXT("已回收上一枚航标（当前 %d/3）"), G04RelayPositions.Num()), true, 1.8f);
}

void AArkCameraPawn::ClearG04RelayBeacons()
{
    G04RelayPositions.Reset();
    for (AActor* B : G04RelayBeaconActors)
    {
        if (IsValid(B)) B->Destroy();
    }
    G04RelayBeaconActors.Reset();
    ClearG04VisualLinks();
}

void AArkCameraPawn::RecomputeG04RelayGraph()
{
    ClearG04VisualLinks();
    Telemetry.G04RelayCount = G04RelayPositions.Num();
    Telemetry.G04ValidEdgeCount = 0;
    Telemetry.bG04Connected = false;

    UWorld* World = GetWorld();
    if (!World || !G04EntryActor.IsValid() || !G04ExitActor.IsValid())
    {
        return;
    }

    UMaterialInterface* ValidMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Voyage/G04/Materials/M_G04_LinkValid.M_G04_LinkValid"));
    UMaterialInterface* BlockedMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Voyage/G04/Materials/M_G04_LinkBlocked.M_G04_LinkBlocked"));

    TArray<FVector> Nodes;
    Nodes.Add(G04EntryActor->GetActorLocation()); // index 0 = Entry
    for (const FVector& P : G04RelayPositions) Nodes.Add(P);
    const int32 ExitIdx = Nodes.Num();
    Nodes.Add(G04ExitActor->GetActorLocation());  // index ExitIdx = Exit

    TArray<TArray<int32>> Adj;
    Adj.SetNum(Nodes.Num());

    FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(ArkG04DustTrace), true, this);
    auto IsClear = [&](const FVector& A, const FVector& B) -> bool
    {
        FHitResult Hit;
        if (!World->LineTraceSingleByChannel(Hit, A, B, ECC_Visibility, TraceParams))
        {
            return true;
        }
        return !(Hit.GetActor() && Hit.GetActor()->ActorHasTag(TEXT("G04_DustWall")));
    };

    // 绘制入口→出口被尘墙阻断的警示红线（仅当尚未连通时提示玩家为何需要绕行）
    if (!IsClear(Nodes[0], Nodes[ExitIdx]))
    {
        SpawnG04Beam(Nodes[0], Nodes[ExitIdx], BlockedMat, 14.0f);
    }

    for (int32 i = 0; i < Nodes.Num(); ++i)
    {
        for (int32 j = i + 1; j < Nodes.Num(); ++j)
        {
            const float Dist = FVector::Dist(Nodes[i], Nodes[j]);
            if (Dist >= G04MinLinkDistCm && Dist <= G04MaxLinkDistCm && IsClear(Nodes[i], Nodes[j]))
            {
                Adj[i].Add(j);
                Adj[j].Add(i);
                ++Telemetry.G04ValidEdgeCount;
                SpawnG04Beam(Nodes[i], Nodes[j], ValidMat, 22.0f);
            }
        }
    }

    // BFS 校验从固定入口（0）能否经中继连通至固定出口（ExitIdx）
    TArray<bool> Visited;
    Visited.Init(false, Nodes.Num());
    TArray<int32> Queue;
    Queue.Add(0);
    Visited[0] = true;
    int32 Head = 0;
    while (Head < Queue.Num())
    {
        const int32 Cur = Queue[Head++];
        if (Cur == ExitIdx)
        {
            Telemetry.bG04Connected = true;
            break;
        }
        for (int32 Nxt : Adj[Cur])
        {
            if (!Visited[Nxt])
            {
                Visited[Nxt] = true;
                Queue.Add(Nxt);
            }
        }
    }
}

void AArkCameraPawn::UpdateX09AimAndVisuals()
{
    Telemetry.X09AimedArcId.Empty();
    Telemetry.X09FirstArcId = X09SelectedA;
    Telemetry.X09SecondArcId = X09SelectedB;

    if (!ViewCamera || X09Arcs.Num() == 0)
    {
        return;
    }

    FMinimalViewInfo ViewInfo;
    ViewCamera->GetCameraView(0.0f, ViewInfo);
    if (APlayerController* PC = Cast<APlayerController>(GetController()))
    {
        int32 W = 0, H = 0;
        PC->GetViewportSize(W, H);
        if (W > 0 && H > 0) ViewInfo.AspectRatio = static_cast<float>(W) / static_cast<float>(H);
    }
    FMatrix V, P, VP;
    UGameplayStatics::GetViewProjectionMatrix(ViewInfo, V, P, VP);

    float BestDist = 0.22f;
    for (const FArkX09ArcEntry& Entry : X09Arcs)
    {
        AActor* A = Entry.Actor.Get();
        if (!A) continue;
        const FPlane Proj = VP.TransformFVector4(FVector4(A->GetActorLocation(), 1.0f));
        if (Proj.W > 0.0f)
        {
            const FVector2D Ndc(Proj.X / Proj.W, Proj.Y / Proj.W);
            const float Dist = Ndc.Size();
            if (Dist < BestDist)
            {
                BestDist = Dist;
                Telemetry.X09AimedArcId = Entry.ArcId;
            }
        }
    }

    Telemetry.X09SpectrumHint = SpectrumHintForX09Arc(Telemetry.X09AimedArcId);

    // 刷新 3 枚弧像标记材质（绿=已配对成功，金=已选中，青=待选）
    UMaterialInterface* IdleMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Voyage/X09/Materials/M_X09_ArcIdle.M_X09_ArcIdle"));
    UMaterialInterface* SelMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Voyage/X09/Materials/M_X09_ArcSelected.M_X09_ArcSelected"));
    UMaterialInterface* MatchMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Voyage/X09/Materials/M_X09_ArcMatched.M_X09_ArcMatched"));
    for (const FArkX09ArcEntry& Entry : X09Arcs)
    {
        if (AActor* A = Entry.Actor.Get())
        {
            if (UStaticMeshComponent* Comp = A->FindComponentByClass<UStaticMeshComponent>())
            {
                const bool bIsSel = (Entry.ArcId == X09SelectedA || Entry.ArcId == X09SelectedB);
                UMaterialInterface* TargetMat = IdleMat;
                if (Telemetry.bX09PairMatched && bIsSel && MatchMat) TargetMat = MatchMat;
                else if (bIsSel && SelMat) TargetMat = SelMat;
                if (TargetMat) Comp->SetMaterial(0, TargetMat);
            }
        }
    }
}

void AArkCameraPawn::SelectX09ArcById(const FString& ArcId)
{
    if (ArcId.IsEmpty())
    {
        ShowToast(TEXT("请将中心准星对准或直接轻点一条发光引力透镜弧（A/B/C）"), false, 2.2f);
        return;
    }

    auto FindGroup = [&](const FString& Id) -> FString
    {
        for (const FArkX09ArcEntry& E : X09Arcs)
        {
            if (E.ArcId == Id) return E.Group;
        }
        return FString();
    };
    auto FindPos = [&](const FString& Id) -> FVector
    {
        for (const FArkX09ArcEntry& E : X09Arcs)
        {
            if (E.ArcId == Id && E.Actor.IsValid()) return E.Actor->GetActorLocation();
        }
        return FVector::ZeroVector;
    };

    if (X09SelectedA.IsEmpty() || Telemetry.bX09PairMatched)
    {
        ClearX09ArcSelection();
        X09SelectedA = ArcId;
        ShowToast(FString::Printf(TEXT("已锁定第 1 条弧像「%s」· 请继续寻找同光谱发射线的第 2 条同源弧"), *ArcId), true, 3.0f);
        UpdateX09AimAndVisuals();
        return;
    }

    if (ArcId == X09SelectedA)
    {
        ShowToast(FString::Printf(TEXT("✗ 配对失败：不能重复选中同一弧像（%s + %s）"), *ArcId, *ArcId), false, 3.0f);
        return;
    }

    const FString GroupA = FindGroup(X09SelectedA);
    const FString GroupB = FindGroup(ArcId);
    if (!GroupA.IsEmpty() && GroupA == GroupB && GroupA == TEXT("niriss-confirmed-pair"))
    {
        X09SelectedB = ArcId;
        Telemetry.bX09PairMatched = true;
        // 在同源双弧之间生成璀璨的爱因斯坦环配对光束
        if (UWorld* World = GetWorld())
        {
            UStaticMesh* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
            UMaterialInterface* MatchMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Voyage/X09/Materials/M_X09_ArcMatched.M_X09_ArcMatched"));
            const FVector PA = FindPos(X09SelectedA);
            const FVector PB = FindPos(X09SelectedB);
            if (CubeMesh && MatchMat && !PA.Equals(PB))
            {
                FActorSpawnParameters SP;
                SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
                if (AStaticMeshActor* Beam = World->SpawnActor<AStaticMeshActor>((PA + PB) * 0.5f, (PB - PA).Rotation(), SP))
                {
                    UStaticMeshComponent* Comp = Beam->GetStaticMeshComponent();
                    Comp->SetMobility(EComponentMobility::Movable);
                    Comp->SetStaticMesh(CubeMesh);
                    Comp->SetMaterial(0, MatchMat);
                    Comp->SetCollisionProfileName(TEXT("NoCollision"));
                    Comp->SetCastShadow(false);
                    Beam->SetActorScale3D(FVector(FVector::Dist(PA, PB) / 100.0f, 0.35f, 0.35f));
                    X09MatchBeamActor = Beam;
                }
            }
        }
        ShowToast(FString::Printf(TEXT("★ 同源透镜弧配对成功（%s + %s · NIRISS 发射线吻合）！请按「拍摄取证」"), *X09SelectedA, *X09SelectedB), true, 4.2f);
    }
    else
    {
        ShowToast(FString::Printf(TEXT("✗ 光谱错配拒绝（%s + %s）：发射线红移不一致，非同一背景星系！"), *X09SelectedA, *ArcId), false, 3.6f);
    }
    UpdateX09AimAndVisuals();
}

void AArkCameraPawn::SelectAimedX09Arc()
{
    UpdateX09AimAndVisuals();
    SelectX09ArcById(Telemetry.X09AimedArcId);
}

void AArkCameraPawn::TrySelectX09ArcAtScreenPos(const FVector2D& ScreenPos)
{
    if (CurrentSector != EArkSectorKind::Lensing_X09 || !ViewCamera) return;
    APlayerController* PC = Cast<APlayerController>(GetController());
    if (!PC) return;
    int32 W = 0, H = 0;
    PC->GetViewportSize(W, H);
    if (W <= 0 || H <= 0) return;

    const FVector2D TapNdc((ScreenPos.X / W) * 2.0f - 1.0f, 1.0f - (ScreenPos.Y / H) * 2.0f);
    FMinimalViewInfo ViewInfo;
    ViewCamera->GetCameraView(0.0f, ViewInfo);
    ViewInfo.AspectRatio = static_cast<float>(W) / static_cast<float>(H);
    FMatrix V, P, VP;
    UGameplayStatics::GetViewProjectionMatrix(ViewInfo, V, P, VP);

    FString BestArc;
    float BestDist = 0.22f;
    for (const FArkX09ArcEntry& Entry : X09Arcs)
    {
        if (AActor* A = Entry.Actor.Get())
        {
            const FPlane Proj = VP.TransformFVector4(FVector4(A->GetActorLocation(), 1.0f));
            if (Proj.W > 0.0f)
            {
                const float D = FVector2D::Distance(TapNdc, FVector2D(Proj.X / Proj.W, Proj.Y / Proj.W));
                if (D < BestDist)
                {
                    BestDist = D;
                    BestArc = Entry.ArcId;
                }
            }
        }
    }
    if (!BestArc.IsEmpty())
    {
        SelectX09ArcById(BestArc);
    }
}

void AArkCameraPawn::ClearX09ArcSelection()
{
    X09SelectedA.Empty();
    X09SelectedB.Empty();
    Telemetry.bX09PairMatched = false;
    Telemetry.X09FirstArcId.Empty();
    Telemetry.X09SecondArcId.Empty();
    if (IsValid(X09MatchBeamActor))
    {
        X09MatchBeamActor->Destroy();
        X09MatchBeamActor = nullptr;
    }
}

bool AArkCameraPawn::EvaluateG02SiriusBInFrame() const
{
    AActor* SiriusB = G02SiriusBAnchor.Get();
    if (!SiriusB || !ViewCamera) return false;
    FMinimalViewInfo ViewInfo;
    ViewCamera->GetCameraView(0.0f, ViewInfo);
    if (APlayerController* PC = Cast<APlayerController>(GetController()))
    {
        int32 W = 0, H = 0;
        PC->GetViewportSize(W, H);
        if (W > 0 && H > 0) ViewInfo.AspectRatio = static_cast<float>(W) / static_cast<float>(H);
    }
    FMatrix V, P, VP;
    UGameplayStatics::GetViewProjectionMatrix(ViewInfo, V, P, VP);
    const FPlane Proj = VP.TransformFVector4(FVector4(SiriusB->GetActorLocation(), 1.0f));
    if (Proj.W <= 0.0f) return false;
    const float NdcX = Proj.X / Proj.W;
    const float NdcY = Proj.Y / Proj.W;
    return FMath::Abs(NdcX) <= SafeNdcLimit && FMath::Abs(NdcY) <= SafeNdcLimit;
}

void AArkCameraPawn::ClearG02BaselineStations()
{
    G02BaselinePositions.Reset();
    for (AActor* A : G02VisualActors)
    {
        if (IsValid(A)) A->Destroy();
    }
    G02VisualActors.Reset();
    Telemetry.G02BaselineCount = 0;
    Telemetry.G02BaselineLengthKm = 0.0f;
    Telemetry.G02IntersectionAngleDeg = 0.0f;
    Telemetry.bG02BaselineValid = false;
}

void AArkCameraPawn::RebuildG02BaselineVisuals()
{
    for (AActor* A : G02VisualActors)
    {
        if (IsValid(A)) A->Destroy();
    }
    G02VisualActors.Reset();

    UWorld* World = GetWorld();
    AActor* SiriusB = G02SiriusBAnchor.Get();
    if (!World || !SiriusB || G02BaselinePositions.Num() == 0) return;

    UStaticMesh* SphereMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    UStaticMesh* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
    UMaterialInterface* StationMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Voyage/Galactic/Materials/M_G02_BaselineStation.M_G02_BaselineStation"));
    UMaterialInterface* LineMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Voyage/Galactic/Materials/M_G02_SightlineValid.M_G02_SightlineValid"));
    UMaterialInterface* TargetMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Voyage/Galactic/Materials/M_G02_SiriusBMarker.M_G02_SiriusBMarker"));
    if (!SphereMesh || !CubeMesh || !StationMat || !LineMat) return;

    auto SpawnBeam = [&](const FVector& A, const FVector& B, UMaterialInterface* Mat, float ThickCm)
    {
        const float Len = FVector::Dist(A, B);
        if (Len < 10.0f) return;
        FActorSpawnParameters SP;
        SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if (AStaticMeshActor* Beam = World->SpawnActor<AStaticMeshActor>((A + B) * 0.5f, (B - A).Rotation(), SP))
        {
            UStaticMeshComponent* Comp = Beam->GetStaticMeshComponent();
            Comp->SetMobility(EComponentMobility::Movable);
            Comp->SetStaticMesh(CubeMesh);
            Comp->SetMaterial(0, Mat);
            Comp->SetCollisionProfileName(TEXT("NoCollision"));
            Comp->SetCastShadow(false);
            Beam->SetActorScale3D(FVector(Len / 100.0f, ThickCm / 100.0f, ThickCm / 100.0f));
            G02VisualActors.Add(Beam);
        }
    };

    const FVector TargetPos = SiriusB->GetActorLocation();
    if (TargetMat)
    {
        FActorSpawnParameters SP;
        SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if (AStaticMeshActor* Mark = World->SpawnActor<AStaticMeshActor>(TargetPos, FRotator::ZeroRotator, SP))
        {
            UStaticMeshComponent* Comp = Mark->GetStaticMeshComponent();
            Comp->SetMobility(EComponentMobility::Movable);
            Comp->SetStaticMesh(SphereMesh);
            Comp->SetMaterial(0, TargetMat);
            Comp->SetCollisionProfileName(TEXT("NoCollision"));
            Comp->SetCastShadow(false);
            Mark->SetActorScale3D(FVector(420.0f));
            G02VisualActors.Add(Mark);
        }
    }

    for (const FVector& StPos : G02BaselinePositions)
    {
        FActorSpawnParameters SP;
        SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if (AStaticMeshActor* Node = World->SpawnActor<AStaticMeshActor>(StPos, FRotator::ZeroRotator, SP))
        {
            UStaticMeshComponent* Comp = Node->GetStaticMeshComponent();
            Comp->SetMobility(EComponentMobility::Movable);
            Comp->SetStaticMesh(SphereMesh);
            Comp->SetMaterial(0, StationMat);
            Comp->SetCollisionProfileName(TEXT("NoCollision"));
            Comp->SetCastShadow(false);
            Node->SetActorScale3D(FVector(280.0f));
            G02VisualActors.Add(Node);
        }
        SpawnBeam(StPos, TargetPos, LineMat, 6500.0f);
    }

    if (G02BaselinePositions.Num() >= 2)
    {
        SpawnBeam(G02BaselinePositions[0], G02BaselinePositions[1], StationMat, 5500.0f);
    }
}

void AArkCameraPawn::RecordG02BaselineStation()
{
    if (CurrentSector != EArkSectorKind::Galactic_Cruise || ActiveGalacticBody != EArkGalacticBody::G02_Sirius)
    {
        return;
    }
    AActor* SiriusB = G02SiriusBAnchor.Get();
    if (!SiriusB)
    {
        ShowToast(TEXT("未找到天狼星 B 测绘锚点"), false, 2.5f);
        return;
    }
    if (ExposureEV > -0.6f)
    {
        ShowToast(FString::Printf(TEXT("✗ 曝光过高（EV %+.1f）：天狼 A 眩光掩盖白矮星 B，请先降曝光至 EV ≤ -0.6"), ExposureEV), false, 3.8f);
        return;
    }
    if (!EvaluateG02SiriusBInFrame())
    {
        ShowToast(TEXT("✗ 天狼星 B 未落入取景框，请调整镜头对准白矮星后再采样"), false, 3.2f);
        return;
    }

    // 严格读取当前活跃实体载体位置：观察机/离舰自由飞行读观察机实位，母舰操控读母舰实位（纯绕天体缩放不移动载体，防止伪造基线）
    const FVector CurPos = (CameraMode == EArkCameraMode::ProbeFlight) ? GetActorLocation() : ShipLocation;
    const FVector TargetPos = SiriusB->GetActorLocation();
    if (G02BaselinePositions.Num() == 0 || G02BaselinePositions.Num() >= 2)
    {
        ClearG02BaselineStations();
        G02BaselinePositions.Add(CurPos);
        Telemetry.G02BaselineCount = 1;
        RebuildG02BaselineVisuals();
        ShowToast(TEXT("✓ 已锁定基线测站 1/2！请驾驶月舰或切换观察机横向飞离 ≥15 km 拉开交会角后再采第 2 点"), true, 4.0f);
        return;
    }

    // 校验第 2 测站基线长度（≥ 15 km）与两条观测视线交会角（15°–150°，严格拒绝共线与反平行退化）
    const FVector P1 = G02BaselinePositions[0];
    const float BaseKm = FVector::Dist(P1, CurPos) / 100000.0f;
    const FVector Dir1 = (TargetPos - P1).GetSafeNormal();
    const FVector Dir2 = (TargetPos - CurPos).GetSafeNormal();
    const float CosAng = FMath::Clamp(FVector::DotProduct(Dir1, Dir2), -1.0f, 1.0f);
    const float AngleDeg = FMath::RadiansToDegrees(FMath::Acos(CosAng));

    if (BaseKm < 15.0f)
    {
        ShowToast(FString::Printf(TEXT("✗ 基线过短（仅 %.1f km < 15 km），请继续横移月舰拉开测绘基线"), BaseKm), false, 3.6f);
        return;
    }
    if (AngleDeg < 15.0f || AngleDeg > 150.0f)
    {
        ShowToast(FString::Printf(TEXT("✗ 两条视线退化共线（交会角 %.1f°，需 15°–150°），请向侧方横移后再采点"), AngleDeg), false, 3.8f);
        return;
    }

    G02BaselinePositions.Add(CurPos);
    Telemetry.G02BaselineCount = 2;
    Telemetry.G02BaselineLengthKm = BaseKm;
    Telemetry.G02IntersectionAngleDeg = AngleDeg;
    Telemetry.bG02BaselineValid = true;
    RebuildG02BaselineVisuals();
    ShowToast(FString::Printf(TEXT("★ 双基线交会成功（基线 %.1f km · 交会角 %.1f°）！按「拍摄取证」完成归档"), BaseKm, AngleDeg), true, 4.5f);
}

void AArkCameraPawn::UpdateSurveyTelemetry(float DeltaSeconds)
{
    if (CurrentSector == EArkSectorKind::LunarRidge_E06)
    {
        bool bInFrame = false, bClear = false;
        int32 RidgeHits = 0;
        EvaluateE06EarthDisc(bInFrame, bClear, RidgeHits);
        Telemetry.bTargetInFrame = bInFrame;
        Telemetry.bLineOfSightClear = bClear;
        Telemetry.E06LateralMeters = FVector::Dist2D(GetActorLocation(), E06StartLocation) / 100.0f;

        if (Telemetry.bMissionCompleted)
            Telemetry.ObjectiveHint = TEXT("月面勘察完成 · 点「去土星看环」开始下一段航行");
        else if (!bClear)
            Telemetry.ObjectiveHint = FString::Printf(TEXT("地球被岩棱遮挡（已横移 %.1fm）· 左手摇杆继续横移"), Telemetry.E06LateralMeters);
        else if (!bInFrame)
            Telemetry.ObjectiveHint = TEXT("地球已显露 · 拖动屏幕让完整地球落入中央取景框");
        else if (Telemetry.E06LateralMeters < 1.8f)
            Telemetry.ObjectiveHint = TEXT("继续横移观察机形成视差后再按「拍摄取证」");
        else
            Telemetry.ObjectiveHint = TEXT("★ 地球已完整显露入镜！点击右下角「拍摄取证」");
    }
    else if (CurrentSector == EArkSectorKind::SaturnIce_K09)
    {
        // 严格遵循 K09_Route.json 的 gate_trigger_radius_m = 0.55 m (55 cm)：两门中心相距 2.05 m，严禁停在入口中心连过两门！
        constexpr float K09GateTriggerRadiusCm = 55.0f;
        const FVector Pos = GetActorLocation();
        if (!Telemetry.bK09GateEnterPassed && K09GateEnterActor.IsValid())
        {
            const float Dist = FVector::Dist(Pos, K09GateEnterActor->GetActorLocation());
            Telemetry.TargetDistanceMeters = Dist / 100.0f;
            if (Dist <= K09GateTriggerRadiusCm)
            {
                Telemetry.bK09GateEnterPassed = true;
                ShowToast(TEXT("✓ 已穿过入口冰门，继续前飞穿过出口门"), true, 2.8f);
            }
        }
        else if (!Telemetry.bK09GateExitPassed && K09GateExitActor.IsValid())
        {
            const float Dist = FVector::Dist(Pos, K09GateExitActor->GetActorLocation());
            Telemetry.TargetDistanceMeters = Dist / 100.0f;
            if (Dist <= K09GateTriggerRadiusCm)
            {
                Telemetry.bK09GateExitPassed = true;
                ShowToast(TEXT("✓ 已穿过出口门！悬停裂缝外对准断面拍摄"), true, 3.2f);
            }
        }

        FString HitMat;
        float HitDistM = -1.0f;
        bool bMainShard = false;
        const bool bFractureAim = EvaluateK09FractureAim(HitMat, HitDistM, bMainShard);
        Telemetry.bK09FractureAimed = bFractureAim;
        Telemetry.AimedMaterialName = HitMat;
        if (Telemetry.bK09GateExitPassed && HitDistM > 0.0f) Telemetry.TargetDistanceMeters = HitDistM;
        Telemetry.bTargetInFrame = bFractureAim;
        Telemetry.bLineOfSightClear = bFractureAim;

        if (Telemetry.bMissionCompleted)
            Telemetry.ObjectiveHint = TEXT("✓ 土星裂冰断面取证已完成 · 可点「星图」探索更多天体");
        else if (!Telemetry.bK09GateEnterPassed)
            Telemetry.ObjectiveHint = FString::Printf(TEXT("1/3 穿入两块冰之间的入口门（距入口 %.1fm）"), FMath::Max(0.0f, Telemetry.TargetDistanceMeters));
        else if (!Telemetry.bK09GateExitPassed)
            Telemetry.ObjectiveHint = FString::Printf(TEXT("2/3 继续前飞穿过出口门（距出口 %.1fm）"), FMath::Max(0.0f, Telemetry.TargetDistanceMeters));
        else if (bFractureAim)
            Telemetry.ObjectiveHint = FString::Printf(TEXT("★ 已锁定裂缝断面（%.2fm）！点击「拍摄取证」"), HitDistM);
        else
            Telemetry.ObjectiveHint = TEXT("3/3 停在主裂缝外 0.5~3.5m 处，对准发光断面拍摄");
    }
    else if (CurrentSector == EArkSectorKind::TitanRadar_S15)
    {
        Telemetry.bS15WavebandValid = (Waveband == EArkWaveband::Radar);
        Telemetry.bS15ExposureValid = (ExposureEV >= -0.6f && ExposureEV <= 0.9f);
        Telemetry.bS15LakeInFrame = EvaluateS15LakeInFrame();
        Telemetry.bTargetInFrame = Telemetry.bS15LakeInFrame;
        Telemetry.bLineOfSightClear = Telemetry.bS15WavebandValid;

        if (Telemetry.bMissionCompleted)
            Telemetry.ObjectiveHint = TEXT("✓ P3 土卫六雷达穿透取证已完成 · 可自由漫游或点「星图」");
        else if (!Telemetry.bS15LakeInFrame)
            Telemetry.ObjectiveHint = TEXT("丽姬亚海湖盆未入镜 · 请拖动视角正对下方极地湖盆");
        else if (!Telemetry.bS15WavebandValid)
            Telemetry.ObjectiveHint = TEXT("厚重甲烷橙霾遮蔽视线 · 点击右下角切换至「雷达 (SAR)」波段穿透");
        else if (!Telemetry.bS15ExposureValid)
            Telemetry.ObjectiveHint = FString::Printf(TEXT("雷达已穿透！请调曝光至 [-0.6~+0.9]（当前 EV %+.1f）使岸线清晰"), ExposureEV);
        else
            Telemetry.ObjectiveHint = FString::Printf(TEXT("★ 丽姬亚海雷达岸线清晰显影（EV %+.1f）！点击「拍摄取证」"), ExposureEV);
    }
    else if (CurrentSector == EArkSectorKind::OrionRelay_G04)
    {
        Telemetry.bTargetInFrame = Telemetry.bG04Connected;
        Telemetry.bLineOfSightClear = Telemetry.bG04Connected;
        if (Telemetry.bMissionCompleted)
            Telemetry.ObjectiveHint = TEXT("✓ P4 猎户座中继布网已完成 · 可点「星图」挑战终章引力透镜");
        else if (Telemetry.bG04Connected)
            Telemetry.ObjectiveHint = FString::Printf(TEXT("★ 中继航路全线打通（%d 条有效链路）！点击「拍摄取证」"), Telemetry.G04ValidEdgeCount);
        else
            Telemetry.ObjectiveHint = FString::Printf(TEXT("已布设 %d/3 航标（有效链路 %d）· 绕尘墙外侧绿环方向飞并点「投放航标」"),
                Telemetry.G04RelayCount, Telemetry.G04ValidEdgeCount);
    }
    else if (CurrentSector == EArkSectorKind::Lensing_X09)
    {
        UpdateX09AimAndVisuals();
        Telemetry.bTargetInFrame = Telemetry.bX09PairMatched;
        Telemetry.bLineOfSightClear = Telemetry.bX09PairMatched;
        if (Telemetry.bMissionCompleted)
            Telemetry.ObjectiveHint = TEXT("✓ P5 引力透镜同源弧配对已完成 · 已收录「宇宙星碑」");
        else if (Telemetry.bX09PairMatched)
            Telemetry.ObjectiveHint = FString::Printf(TEXT("★ 同源弧 %s + %s 配对吻合！点击右下角「拍摄取证」"), *X09SelectedA, *X09SelectedB);
        else if (!X09SelectedA.IsEmpty())
            Telemetry.ObjectiveHint = FString::Printf(TEXT("已选第 1 条「%s」· %s"), *X09SelectedA, *Telemetry.X09SpectrumHint);
        else
            Telemetry.ObjectiveHint = Telemetry.X09SpectrumHint;
    }
    else if (CurrentSector == EArkSectorKind::Mooring_E04)
    {
        Telemetry.TargetDistanceMeters = GetOrbitDistanceMeters();
        const float PortDistKm = ShipLocation.Size() / 100000.0f;
        const float EarthAltKm = bHasOrbitalEarth
            ? FMath::Max(0.0f, (FVector::Dist(ShipLocation, OrbitalEarthCenter) - OrbitalEarthRadiusCm) / 100000.0f)
            : 34.0f;
        Telemetry.ObjectiveHint = (CameraMode == EArkCameraMode::OrbitInspect)
            ? FString::Printf(TEXT("已锁定星舰 · 距母港 %.1f km · 轨高 %.1f km · 摇杆驾驶 / 拖动转视角"), PortDistKm, EarthAltKm)
            : FString::Printf(TEXT("自由视角 · 距母港 %.1f km · 轨高 %.1f km · 摇杆移镜头 / 拖动环顾"), PortDistKm, EarthAltKm);
    }
    else if (CurrentSector == EArkSectorKind::SolarSystem_Cruise)
    {
        Telemetry.TargetDistanceMeters = GetOrbitDistanceMeters();
        if (ActiveSolarBody == EArkSolarBody::S00_Overview)
        {
            Telemetry.ObjectiveHint = TEXT("太阳系全景 · 太阳 + 水·金·地·火·木·土·天·海 · 点上方行星名跃迁近轨");
        }
        else if (HasLocalTour())
        {
            Telemetry.ObjectiveHint = GetTourHint();
        }
        else
        {
            const float AltKm = bHasOrbitalEarth
                ? FMath::Max(0.0f, (FVector::Dist(ShipLocation, OrbitalEarthCenter) - OrbitalEarthRadiusCm) / 100000.0f)
                : 20.0f;
            Telemetry.ObjectiveHint = FString::Printf(
                TEXT("%s · 轨高 %.1f km · %s"),
                *Telemetry.ActiveSolarName, AltKm, *Telemetry.ActiveSolarFact);
        }
    }
    else if (CurrentSector == EArkSectorKind::Galactic_Cruise)
    {
        Telemetry.TargetDistanceMeters = GetOrbitDistanceMeters();
        if (ActiveGalacticBody == EArkGalacticBody::G02_Sirius)
        {
            Telemetry.bG02ExposureValid = (ExposureEV <= -0.6f);
            Telemetry.bG02SiriusBInFrame = EvaluateG02SiriusBInFrame();
            Telemetry.bTargetInFrame = Telemetry.bG02SiriusBInFrame;
            Telemetry.bLineOfSightClear = Telemetry.bG02ExposureValid;

            if (Telemetry.bG02Completed)
                Telemetry.ObjectiveHint = TEXT("✓ G02 天狼双星双基线测绘已完成 · 可继续自由巡航其他银河奇观");
            else if (Telemetry.bG02BaselineValid)
                Telemetry.ObjectiveHint = FString::Printf(TEXT("★ 天狼星 B 双基线交会角 %.1f° 已锁定！按「拍摄取证」归档"), Telemetry.G02IntersectionAngleDeg);
            else if (!Telemetry.bG02ExposureValid)
                Telemetry.ObjectiveHint = FString::Printf(TEXT("G02 天狼双星 · 曝光过高（EV %+.1f），先按「EV−」降至 ≤-0.6 分离白矮星 B"), ExposureEV);
            else if (Telemetry.G02BaselineCount == 0)
                Telemetry.ObjectiveHint = TEXT("★ 已分离白矮星 B！对准双星后按「定位基线 (0/2)」锁定第 1 测站");
            else
                Telemetry.ObjectiveHint = TEXT("第 1 测站已锁定 · 左手摇杆横向飞离 ≥15 km 后按「定位基线 (1/2)」");
        }
        else
        {
            Telemetry.ObjectiveHint = HasLocalTour() ? GetTourHint() :
                FString::Printf(TEXT("%s · %s"), *Telemetry.ActiveGalacticName, *Telemetry.ActiveGalacticFact);
        }
    }
    else if (CurrentSector == EArkSectorKind::Extragalactic_Cruise)
    {
        Telemetry.TargetDistanceMeters = GetOrbitDistanceMeters();
        if (HasRegionView())
        {
            const bool bLmc = ActiveExtragalacticBody == EArkExtragalacticBody::X05_LMC;
            Telemetry.ObjectiveHint = RegionWeight >= 0.5f
                ? (bLmc ? TEXT("蜘蛛星云 · 拖动环顾气泡壁，拉远回到大麦哲伦云") : TEXT("双核重叠区 · 拖动环顾尘带，拉远查看潮汐尾"))
                : (bLmc ? TEXT("大麦哲伦云 · 放大查看蜘蛛星云") : TEXT("触须星系 · 放大查看双核与恒星形成区"));
        }
        else
        {
            Telemetry.ObjectiveHint = HasLocalTour() ? GetTourHint() :
                FString::Printf(TEXT("%s · %s"), *Telemetry.ActiveExtragalacticName, *Telemetry.ActiveExtragalacticFact);
        }
    }
}

bool AArkCameraPawn::EvaluateE06EarthDisc(bool& OutInSafeFrame, bool& OutAllClear, int32& OutRidgeHits) const
{
    OutInSafeFrame = false;
    OutAllClear = false;
    OutRidgeHits = 0;

    AActor* Earth = EarthActor.Get();
    if (!Earth || !ViewCamera || !GetWorld()) return false;

    FMinimalViewInfo ViewInfo;
    ViewCamera->GetCameraView(0.0f, ViewInfo);
    if (APlayerController* PC = Cast<APlayerController>(GetController()))
    {
        int32 SizeX = 0, SizeY = 0;
        PC->GetViewportSize(SizeX, SizeY);
        if (SizeX > 0 && SizeY > 0) ViewInfo.AspectRatio = static_cast<float>(SizeX) / static_cast<float>(SizeY);
    }

    FMatrix ViewMat, ProjMat, ViewProjMat;
    UGameplayStatics::GetViewProjectionMatrix(ViewInfo, ViewMat, ProjMat, ViewProjMat);

    FVector Center, Extent;
    Earth->GetActorBounds(false, Center, Extent);
    const float Radius = FMath::Min3(Extent.X, Extent.Y, Extent.Z);
    const FVector Origin = ViewInfo.Location;
    const FVector ToCenter = Center - Origin;
    const float Dist = ToCenter.Size();
    if (Dist <= Radius + 1.0f) return false;

    const FVector Dir = ToCenter / Dist;
    const FVector Side = FVector::CrossProduct(Dir, FVector::UpVector).GetSafeNormal();
    const FVector Up = FVector::CrossProduct(Side, Dir).GetSafeNormal();
    const FVector RingCenter = Center - Dir * (Radius * Radius / Dist);
    const float RingRadius = Radius * FMath::Sqrt(FMath::Max(0.0f, 1.0f - (Radius * Radius) / (Dist * Dist)));

    TArray<FVector> Samples;
    Samples.Reserve(33);
    Samples.Add(Center);
    for (int32 i = 0; i < 32; ++i)
    {
        const float Angle = (2.0f * PI * i) / 32.0f;
        Samples.Add(RingCenter + (Side * FMath::Cos(Angle) + Up * FMath::Sin(Angle)) * RingRadius);
    }

    bool bAllInside = true;
    int32 ClearCount = 0;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(ArkE06EarthTrace), true, this);
    for (const FVector& Pt : Samples)
    {
        const FPlane Projected = ViewProjMat.TransformFVector4(FVector4(Pt, 1.0f));
        if (Projected.W <= 0.0f)
        {
            bAllInside = false;
        }
        else
        {
            const float NdcX = Projected.X / Projected.W;
            const float NdcY = Projected.Y / Projected.W;
            if (FMath::Abs(NdcX) > SafeNdcLimit || FMath::Abs(NdcY) > SafeNdcLimit) bAllInside = false;
        }

        FHitResult Hit;
        if (!GetWorld()->LineTraceSingleByChannel(Hit, Origin, Pt, ECC_Visibility, Params))
        {
            ++ClearCount;
        }
        else if (Hit.GetActor() && Hit.GetActor()->ActorHasTag(TEXT("E06_Ridge")))
        {
            ++OutRidgeHits;
        }
    }

    OutInSafeFrame = bAllInside;
    OutAllClear = (ClearCount == Samples.Num());
    return OutInSafeFrame && OutAllClear;
}

bool AArkCameraPawn::EvaluateK09FractureAim(FString& OutMaterialName, float& OutDistanceMeters, bool& OutHitMainShard) const
{
    OutMaterialName.Empty();
    OutDistanceMeters = -1.0f;
    OutHitMainShard = false;
    if (!ViewCamera || !GetWorld()) return false;

    const FVector Start = ViewCamera->GetComponentLocation();
    const FVector End = Start + ViewCamera->GetForwardVector() * 500.0f;

    FCollisionQueryParams Params(SCENE_QUERY_STAT(ArkK09FractureTrace), true, this);
    Params.bReturnFaceIndex = true;
    FHitResult Hit;
    if (!GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params)) return false;

    OutDistanceMeters = Hit.Distance / 100.0f;
    OutHitMainShard = Hit.GetActor() && Hit.GetActor()->ActorHasTag(TEXT("IceShard1"));

    if (UPrimitiveComponent* Prim = Hit.GetComponent())
    {
        int32 SectionIdx = 0;
        if (UMaterialInterface* Mat = Prim->GetMaterialFromCollisionFaceIndex(Hit.FaceIndex, SectionIdx))
        {
            OutMaterialName = Mat->GetName();
        }
    }

    return OutHitMainShard && (OutDistanceMeters >= 0.5f && OutDistanceMeters <= 3.5f) && OutMaterialName.Contains(TEXT("MI_IceFracture"));
}

void AArkCameraPawn::ComputeBodyOrbitLimits(float& OutMinCm, float& OutMaxCm) const
{
    OutMinCm = 100.0f;
    OutMaxCm = 5000000000.0f;
    if (CameraMode != EArkCameraMode::OrbitBody) return;

    // 距离均从观测锚点量起。环绕看整体，进入结构内部使用独立的飞行模式。
    float Limit = 0.0f;
    if (CurrentSector == EArkSectorKind::SolarSystem_Cruise && ActiveSolarBody != EArkSolarBody::S00_Overview)
    {
        Limit = 2.0f;
    }
    else if (CurrentSector == EArkSectorKind::Galactic_Cruise)
    {
        switch (ActiveGalacticBody)
        {
        case EArkGalacticBody::G01_Proxima:
        case EArkGalacticBody::G03_Pleiades: Limit = 1.72f; break;
        case EArkGalacticBody::G02_Sirius: Limit = 1.20f; break;
        case EArkGalacticBody::G07_M13: Limit = 0.05f; break;
        case EArkGalacticBody::G05_CrabM1:
        case EArkGalacticBody::G08_Pillars: Limit = 0.78f; break;
        case EArkGalacticBody::G06_RingM57: Limit = 1.35f; break;
        case EArkGalacticBody::G09_Horsehead: Limit = 1.75f; break;
        case EArkGalacticBody::G10_Homunculus: Limit = 1.65f; break;
        case EArkGalacticBody::G12_SgrA: Limit = 1.43f; break;
        default: Limit = 1.18f; break;
        }
    }
    else if (CurrentSector == EArkSectorKind::Extragalactic_Cruise)
    {
        switch (ActiveExtragalacticBody)
        {
        case EArkExtragalacticBody::X02_Whirlpool: Limit = 0.54f; break;
        case EArkExtragalacticBody::X05_LMC: Limit = 0.77f; break;
        case EArkExtragalacticBody::X06_Antennae: Limit = 1.04f; break;
        case EArkExtragalacticBody::X09_SMACS0723: Limit = 2.18f; break;
        default: Limit = 1.35f; break;
        }
    }
    OutMinCm = FMath::Max(OutMinCm, Limit * CurrentBodyOrbitRadiusCm);
}

void AArkCameraPawn::SetSunBand(int32 BandIndex)
{
    ActiveSunBand = FMath::Clamp(BandIndex, 0, 2);
    const TCHAR* MatPaths[3] = {
        TEXT("/Game/Voyage/Solar/Materials/M_S01_AIA171.M_S01_AIA171"),
        TEXT("/Game/Voyage/Solar/Materials/M_S01_HMI.M_S01_HMI"),
        TEXT("/Game/Voyage/Solar/Materials/M_S01_AIA304.M_S01_AIA304"),
    };
    const TCHAR* BandLabels[3] = {
        TEXT("AIA 171 Å 黄金热日冕（含 184 条三维磁弧）"),
        TEXT("HMI 连续谱光球与黑子群（真实临边暗化）"),
        TEXT("AIA 304 Å 炽红色球与日珥（含 72 条三维日珥）"),
    };

    if (AActor* Globe = S01SunGlobeActor.Get())
    {
        if (UStaticMeshComponent* Comp = Globe->FindComponentByClass<UStaticMeshComponent>())
        {
            if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, MatPaths[ActiveSunBand]))
            {
                Comp->SetMaterial(0, Mat);
            }
        }
    }
    if (AActor* Loops171 = S01SunLoops171Actor.Get())
    {
        Loops171->SetActorHiddenInGame(ActiveSunBand != 0 || ActiveSolarBody != EArkSolarBody::S01_Sun);
    }
    if (AActor* Loops304 = S01SunLoops304Actor.Get())
    {
        Loops304->SetActorHiddenInGame(ActiveSunBand != 2 || ActiveSolarBody != EArkSolarBody::S01_Sun);
    }
    ShowToast(FString::Printf(TEXT("★ 太阳波段：%s"), BandLabels[ActiveSunBand]), true, 2.2f);
}

void AArkCameraPawn::AddOrbitOrLookInput(float DeltaYawDeg, float DeltaPitchDeg)
{
    if (HasLocalTour() && (FMath::Abs(DeltaYawDeg) > 0.01f || FMath::Abs(DeltaPitchDeg) > 0.01f))
    {
        bTourLookAdjusted = true;
    }
    if (CameraMode == EArkCameraMode::OrbitInspect || CameraMode == EArkCameraMode::OrbitBody)
    {
        const float MaxPitch = (CameraMode == EArkCameraMode::OrbitBody) ? 85.0f : 76.0f;
        TargetOrbitYaw += DeltaYawDeg;
        TargetOrbitPitch = FMath::Clamp(TargetOrbitPitch + DeltaPitchDeg, -MaxPitch, MaxPitch);
    }
    else
    {
        const float Scale = (CurrentSector == EArkSectorKind::Lensing_X09) ? 0.14f : 1.0f;
        FlightYaw += DeltaYawDeg * Scale;
        FlightPitch = FMath::Clamp(FlightPitch + DeltaPitchDeg * Scale, -82.0f, 82.0f);
    }
}

void AArkCameraPawn::ApplyPinchZoomFactor(float PinchRatio)
{
    if (PinchRatio <= 0.01f) return;
    if (CameraMode == EArkCameraMode::OrbitInspect || CameraMode == EArkCameraMode::OrbitBody)
    {
        // 指数级双指捏合（1.85 次幂），顺手双指即可实现从微观表面到数万公里深空的无限缩放
        const float BoostedRatio = FMath::Pow(PinchRatio, 1.85f);
        TargetOrbitDistance = FMath::Clamp(TargetOrbitDistance / BoostedRatio, MinOrbitDistance, MaxOrbitDistance);
    }
    else
    {
        SetFocalLengthMm(FocalLengthMm * PinchRatio);
    }
}

void AArkCameraPawn::AdjustZoomStep(float StepSign)
{
    ApplyPinchZoomFactor((StepSign > 0.0f) ? 1.48f : (1.0f / 1.48f));
}

void AArkCameraPawn::SetContinuousZoomInput(float Axis)
{
    ZoomHoldAxis = FMath::Clamp(Axis, -1.0f, 1.0f);
}

float AArkCameraPawn::GetZoomNormalized() const
{
    if (MaxOrbitDistance <= MinOrbitDistance + 1.0f) return 0.5f;
    const float LogMin = FMath::Loge(MinOrbitDistance);
    const float LogMax = FMath::Loge(MaxOrbitDistance);
    const float LogCur = FMath::Loge(FMath::Clamp(TargetOrbitDistance, MinOrbitDistance, MaxOrbitDistance));
    return FMath::Clamp(1.0f - (LogCur - LogMin) / (LogMax - LogMin), 0.0f, 1.0f);
}

void AArkCameraPawn::SetZoomNormalized(float Alpha)
{
    const float LogMin = FMath::Loge(MinOrbitDistance);
    const float LogMax = FMath::Loge(MaxOrbitDistance);
    TargetOrbitDistance = FMath::Exp(FMath::Lerp(LogMax, LogMin, FMath::Clamp(Alpha, 0.0f, 1.0f)));
}

void AArkCameraPawn::SetMoveStickInput(const FVector2D& StickXY)
{
    if (HasLocalTour())
    {
        if (StickXY.SizeSquared() <= 0.15f * 0.15f)
        {
            MoveStick = FVector2D::ZeroVector;
            bTourStickHeld = false;
            return;
        }
        if (bTourStickHeld) return;
    }
    MoveStick = StickXY.GetClampedToMaxSize(1.0f);
}

void AArkCameraPawn::SetAltitudeInput(float VerticalAxis)
{
    if (HasLocalTour())
    {
        if (FMath::Abs(VerticalAxis) <= 0.15f)
        {
            AltitudeAxis = 0.0f;
            bTourAltitudeHeld = false;
            return;
        }
        if (bTourAltitudeHeld) return;
    }
    AltitudeAxis = FMath::Clamp(VerticalAxis, -1.0f, 1.0f);
}

void AArkCameraPawn::TriggerEmergencyBrake()
{
    if (HasLocalTour()) SuspendLocalTour();
    MoveStick = FVector2D::ZeroVector;
    AltitudeAxis = 0.0f;
    FlightVelocity = FVector::ZeroVector;
    ShipVelocity = FVector::ZeroVector;
    ShowToast(TEXT("■ 前向反推急刹 · 已悬停锁定"), true, 1.8f);
}

void AArkCameraPawn::ToggleCameraMode()
{
    // 跟舰和自由环顾之间切换时保留航程，切回天体环绕则结束本次航行。
    if (HasLocalTour() && HasDeepPath() && CameraMode == EArkCameraMode::ProbeFlight)
    {
        if (CurrentSector == EArkSectorKind::Galactic_Cruise) WarpToGalacticBody(ActiveGalacticBody);
        else WarpToExtragalacticBody(ActiveExtragalacticBody);
        return;
    }
    if (SupportsBodyOrbit())
    {
        if (CameraMode == EArkCameraMode::OrbitBody)
        {
            SetCameraMode(EArkCameraMode::OrbitInspect);
            ShowToast(TEXT("已切至「锁定星舰」· 左手摇杆驾驶主舰 · 双指大幅缩放"), true, 2.6f);
        }
        else if (CameraMode == EArkCameraMode::OrbitInspect)
        {
            SetCameraMode(EArkCameraMode::ProbeFlight);
            ShowToast(TEXT("已切至「自由视角」· 拖动自由环顾宇宙"), true, 2.6f);
        }
        else
        {
            SetCameraMode(EArkCameraMode::OrbitBody);
            ShowToast(TEXT("已切至「绕天体360°」· 拖动环绕，双指调整观察距离"), true, 2.8f);
        }
        return;
    }

    if (CameraMode == EArkCameraMode::OrbitInspect)
    {
        SetCameraMode(EArkCameraMode::ProbeFlight);
        ShowToast(TEXT("已解除星舰视角锁定 · 拖动屏幕可自由环顾宇宙"), true, 2.6f);
    }
    else
    {
        SetCameraMode(EArkCameraMode::OrbitInspect);
        ShowToast(TEXT("已重新锁定星舰中心 · 左手摇杆驾驶月舰移动"), true, 2.6f);
    }
}

void AArkCameraPawn::SetCameraMode(EArkCameraMode NewMode)
{
    if (CameraMode == NewMode) return;
    CameraMode = NewMode;
    FlightVelocity = FVector::ZeroVector;
    ShipVelocity = FVector::ZeroVector;
    if (CameraMode == EArkCameraMode::ProbeFlight)
    {
        const FRotator CurRot = GetActorRotation();
        FlightYaw = CurRot.Yaw;
        FlightPitch = CurRot.Pitch;
    }
    else if (CameraMode == EArkCameraMode::OrbitBody && SupportsBodyOrbit())
    {
        OrbitFocus = CurrentBodyOrbitCenter;
        ComputeBodyOrbitLimits(MinOrbitDistance, MaxOrbitDistance);
        const FVector Offset = GetActorLocation() - OrbitFocus;
        const float CurDist = Offset.Size();
        const float DefaultDist = (ActiveSolarBody == EArkSolarBody::S10_Saturn)
            ? (CurrentBodyOrbitRadiusCm * 5.2f)
            : FMath::Max(CurrentBodyOrbitRadiusCm * 3.4f, 6400000.0f);
        OrbitDistance = TargetOrbitDistance = FMath::Clamp(
            (CurDist > MinOrbitDistance * 0.5f && CurDist < MaxOrbitDistance) ? CurDist : DefaultDist,
            MinOrbitDistance, MaxOrbitDistance);
        const FRotator DirRot = Offset.IsNearlyZero() ? FRotator(16.0f, -135.0f, 0.0f) : Offset.Rotation();
        OrbitYaw = TargetOrbitYaw = DirRot.Yaw;
        OrbitPitch = TargetOrbitPitch = FMath::Clamp(-DirRot.Pitch, -85.0f, 85.0f);
    }
    else
    {
        if (CurrentSector == EArkSectorKind::Mooring_E04
            || CurrentSector == EArkSectorKind::SolarSystem_Cruise
            || CurrentSector == EArkSectorKind::Galactic_Cruise
            || CurrentSector == EArkSectorKind::Extragalactic_Cruise)
        {
            OrbitFocus = ShipLocation + FRotator(0.0f, ShipYaw, 0.0f).RotateVector(ShipLocalFocusOffset);
            MinOrbitDistance = 100.0f;
            MaxOrbitDistance = 5000000000.0f;
        }
        const FVector Offset = GetActorLocation() - OrbitFocus;
        OrbitDistance = TargetOrbitDistance = FMath::Clamp(
            (Offset.Size() > 600000.0f) ? 178000.0f : Offset.Size(),
            MinOrbitDistance, MaxOrbitDistance);
        const FRotator DirRot = Offset.IsNearlyZero() ? FRotator(16.0f, -124.0f, 0.0f) : Offset.Rotation();
        OrbitYaw = TargetOrbitYaw = DirRot.Yaw;
        OrbitPitch = TargetOrbitPitch = FMath::Clamp(-DirRot.Pitch, -76.0f, 76.0f);
    }
}

void AArkCameraPawn::CycleFocalLength()
{
    int32 BestIdx = 0;
    float BestDiff = FLT_MAX;
    for (int32 i = 0; i < UE_ARRAY_COUNT(FocalPresets); ++i)
    {
        const float Diff = FMath::Abs(FocalPresets[i] - FocalLengthMm);
        if (Diff < BestDiff) { BestDiff = Diff; BestIdx = i; }
    }
    SetFocalLengthMm(FocalPresets[(BestIdx + 1) % UE_ARRAY_COUNT(FocalPresets)]);
    ShowToast(FString::Printf(TEXT("镜头焦段：%.0f mm"), FocalLengthMm), true, 1.5f);
}

void AArkCameraPawn::SetFocalLengthMm(float NewFocalMm)
{
    FocalLengthMm = FMath::Clamp(NewFocalMm, 18.0f, 200.0f);
    ApplyOpticsSettings();
}

void AArkCameraPawn::CycleWaveband()
{
    const int32 Next = (static_cast<int32>(Waveband) + 1) % 4;
    SetWaveband(static_cast<EArkWaveband>(Next));
    const TCHAR* Names[] = { TEXT("可见光 (Optical)"), TEXT("近红外 (IR)"), TEXT("合成孔径雷达 (SAR)"), TEXT("射电亚毫米 (Radio)") };
    ShowToast(FString::Printf(TEXT("观测波段：%s"), Names[Next]), true, 1.6f);
}

void AArkCameraPawn::SetWaveband(EArkWaveband NewBand)
{
    Waveband = NewBand;
    ApplyOpticsSettings();
}

void AArkCameraPawn::AdjustExposureEV(float DeltaEV)
{
    SetExposureEV(ExposureEV + DeltaEV);
}

void AArkCameraPawn::SetExposureEV(float NewEV)
{
    ExposureEV = FMath::Clamp(NewEV, -2.5f, 2.5f);
    ApplyOpticsSettings();
}

void AArkCameraPawn::AdjustStarfieldBrightness(float Delta)
{
    SetStarfieldBrightness(StarfieldBrightness + Delta);
}

void AArkCameraPawn::SetStarfieldBrightness(float Brightness)
{
    StarfieldBrightness = FMath::Clamp(Brightness, 0.2f, 5.0f);
    if (SkyDynamicMaterial) SkyDynamicMaterial->SetScalarParameterValue(TEXT("StarfieldBrightness"), StarfieldBrightness);
}

void AArkCameraPawn::CycleStarfieldBrightness()
{
    if (StarfieldBrightness < 0.8f)
    {
        SetStarfieldBrightness(1.15f);
        ShowToast(TEXT("背景星场亮度：标准（1.15×）"), true, 1.8f);
    }
    else if (StarfieldBrightness < 1.8f)
    {
        SetStarfieldBrightness(2.35f);
        ShowToast(TEXT("背景星场亮度：璀璨深空（2.35×）"), true, 1.8f);
    }
    else
    {
        SetStarfieldBrightness(0.45f);
        ShowToast(TEXT("背景星场亮度：柔和写实（0.45×）"), true, 1.8f);
    }
}

void AArkCameraPawn::SetHabitatLightIntensity(float NewIntensity)
{
    HabitatLightIntensity = FMath::Clamp(NewIntensity, 0.0f, 60.0f);
    for (const TWeakObjectPtr<UPointLightComponent>& WeakLight : HabitatLightComponents)
    {
        if (UPointLightComponent* PLC = WeakLight.Get())
        {
            PLC->SetIntensity(HabitatLightIntensity);
        }
    }
}

void AArkCameraPawn::CycleHabitatLightIntensity()
{
    if (HabitatLightIntensity < 10.0f)
    {
        SetHabitatLightIntensity(18.0f);
        ShowToast(TEXT("月舰生态廊暖光：标准（18）"), true, 1.8f);
    }
    else if (HabitatLightIntensity < 30.0f)
    {
        SetHabitatLightIntensity(42.0f);
        ShowToast(TEXT("月舰生态廊暖光：璀璨（42）"), true, 1.8f);
    }
    else
    {
        SetHabitatLightIntensity(4.0f);
        ShowToast(TEXT("月舰生态廊暖光：静默微光（4）"), true, 1.8f);
    }
}

void AArkCameraPawn::SetInspectDistanceInstant(float DistanceCm, float YawDeg, float PitchDeg)
{
    OrbitDistance = TargetOrbitDistance = FMath::Clamp(DistanceCm, MinOrbitDistance, MaxOrbitDistance);
    OrbitYaw = TargetOrbitYaw = YawDeg;
    OrbitPitch = TargetOrbitPitch = FMath::Clamp(PitchDeg, -85.0f, 85.0f);
    UpdateOrbitCamera(1.0f);
    UpdateSkyDomeTransform();
}

void AArkCameraPawn::ToggleProbeLight()
{
    bProbeLightOn = !bProbeLightOn;
    ProbeSpotLight->SetVisibility(bProbeLightOn);
    ShowToast(bProbeLightOn ? TEXT("观察机补光灯：开启") : TEXT("观察机补光灯：关闭"), true, 1.4f);
}

void AArkCameraPawn::ApplyOpticsSettings()
{
    if (!ViewCamera) return;
    ViewCamera->SetFieldOfView(FovFromFocalMm(FocalLengthMm));

    FPostProcessSettings& PP = ViewCamera->PostProcessSettings;
    PP.bOverride_AutoExposureMethod = true;
    PP.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
    PP.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
    PP.AutoExposureApplyPhysicalCameraExposure = false;
    PP.bOverride_AutoExposureBias = true;
    PP.AutoExposureBias = ExposureEV;
    PP.bOverride_ColorSaturation = true;
    PP.bOverride_ColorGain = true;
    PP.bOverride_ColorContrast = true;

    switch (Waveband)
    {
    case EArkWaveband::Visible:
        PP.ColorSaturation = FVector4(1.04f, 1.04f, 1.04f, 1.0f);
        PP.ColorGain = FVector4(1.0f, 1.0f, 1.0f, 1.0f);
        PP.ColorContrast = FVector4(1.02f, 1.02f, 1.02f, 1.0f);
        break;
    case EArkWaveband::Infrared:
        PP.ColorSaturation = FVector4(0.65f, 0.65f, 0.65f, 1.0f);
        PP.ColorGain = FVector4(1.42f, 0.72f, 0.42f, 1.0f);
        PP.ColorContrast = FVector4(1.18f, 1.12f, 1.08f, 1.0f);
        break;
    case EArkWaveband::Radar:
        if (CurrentSector == EArkSectorKind::TitanRadar_S15)
        {
            // 保留 Cassini PIA17031 雷达假彩色金黄岸线与暗黑液态甲烷海的高对比仪器色
            PP.ColorSaturation = FVector4(1.05f, 1.05f, 1.05f, 1.0f);
            PP.ColorGain = FVector4(1.06f, 1.04f, 1.02f, 1.0f);
            PP.ColorContrast = FVector4(1.14f, 1.14f, 1.14f, 1.0f);
        }
        else
        {
            PP.ColorSaturation = FVector4(0.30f, 0.30f, 0.30f, 1.0f);
            PP.ColorGain = FVector4(0.75f, 1.18f, 1.32f, 1.0f);
            PP.ColorContrast = FVector4(1.28f, 1.28f, 1.28f, 1.0f);
        }
        break;
    case EArkWaveband::Radio:
        PP.ColorSaturation = FVector4(0.50f, 0.50f, 0.50f, 1.0f);
        PP.ColorGain = FVector4(1.22f, 0.85f, 1.35f, 1.0f);
        PP.ColorContrast = FVector4(1.22f, 1.15f, 1.25f, 1.0f);
        break;
    }

    if (SkyDynamicMaterial)
    {
        SkyDynamicMaterial->SetScalarParameterValue(TEXT("StarfieldBrightness"), StarfieldBrightness);
    }
}

void AArkCameraPawn::CaptureShutterPhoto()
{
    if (FScreenshotRequest::IsScreenshotRequested())
    {
        ShowToast(TEXT("正在保存上一张照片"), false, 1.0f);
        return;
    }
    ShutterFlashAlpha = 0.85f;
    bool bPassed = false;
    bool bRingDiscovery = false;
    FString Summary;
    bool bMarkSector = false;

    if (CurrentSector == EArkSectorKind::LunarRidge_E06)
    {
        bool bInFrame = false, bClear = false;
        int32 RidgeHits = 0;
        EvaluateE06EarthDisc(bInFrame, bClear, RidgeHits);
        const float LateralM = FVector::Dist2D(GetActorLocation(), E06StartLocation) / 100.0f;
        if (!bClear)
        {
            Summary = FString::Printf(TEXT("E06 留念照（地球尚被岩棱遮挡 · 横移 %.1fm）"), LateralM);
            ShowToast(TEXT("✓ 已留存普通照片 · 取证未通过：地球仍被岩棱遮挡，请左手摇杆继续横移"), false, 3.8f);
        }
        else if (!bInFrame)
        {
            Summary = FString::Printf(TEXT("E06 留念照（地球未完整入镜 · 横移 %.1fm）"), LateralM);
            ShowToast(TEXT("✓ 已留存普通照片 · 取证未通过：地球未完整落入取景框，请微调镜头"), false, 3.8f);
        }
        else if (!Telemetry.bE06StartedOccluded || LateralM < 1.8f)
        {
            Summary = FString::Printf(TEXT("E06 留念照（横移 %.1fm 不足视差要求）"), LateralM);
            ShowToast(TEXT("✓ 已留存普通照片 · 取证未通过：需从遮挡起点横移形成视差后再拍摄"), false, 3.8f);
        }
        else
        {
            bPassed = bMarkSector = true;
            Telemetry.bMissionCompleted = true;
            Summary = FString::Printf(TEXT("地球从岩棱后升起 · 月面勘察完成 · 横移 %.1f 米"), LateralM);
            ShowToast(TEXT("已收录「岩棱上的地球」，可以前往土星了"), true, 4.0f);
        }
    }
    else if (CurrentSector == EArkSectorKind::SaturnIce_K09)
    {
        FString HitMat;
        float DistM = -1.0f;
        bool bMainShard = false;
        const bool bAimOk = EvaluateK09FractureAim(HitMat, DistM, bMainShard);
        if (!Telemetry.bK09GateEnterPassed || !Telemetry.bK09GateExitPassed)
        {
            Summary = TEXT("K09 留念照（尚未依序穿过入口门与出口门）");
            ShowToast(TEXT("✓ 已留存普通照片 · 取证未通过：须先依次穿过两块冰之间的入口门与出口门"), false, 3.8f);
        }
        else if (HitMat.Contains(TEXT("MI_IceCrust")))
        {
            Summary = TEXT("K09 留念照（拍到冰体外壳而非裂缝断面）");
            ShowToast(TEXT("✓ 已留存普通照片 · 取证未通过：拍到的是冰体外壳，请对准主裂缝断面"), false, 3.8f);
        }
        else if (!bAimOk)
        {
            Summary = TEXT("K09 留念照（未在 0.5~3.5m 对准主裂缝断面）");
            ShowToast(TEXT("✓ 已留存普通照片 · 取证未通过：请在裂缝外 0.5~3.5m 对准主裂冰断面"), false, 3.8f);
        }
        else
        {
            bPassed = bMarkSector = true;
            Telemetry.bMissionCompleted = true;
            Summary = FString::Printf(TEXT("P2 土星裂冰断面通过 · %.2fm · %.0fmm"), DistM, FocalLengthMm);
            ShowToast(TEXT("✓ P2 土星裂冰断面取证通过！已归档至「方舟星碑」"), true, 4.0f);
        }
    }
    else if (CurrentSector == EArkSectorKind::TitanRadar_S15)
    {
        if (!EvaluateS15LakeInFrame())
        {
            Summary = TEXT("S15 留念照（丽姬亚海湖盆未入镜）");
            ShowToast(TEXT("✓ 已留存普通照片 · 取证未通过：背对或未将丽姬亚海湖盆纳入取景框"), false, 3.6f);
        }
        else if (Waveband != EArkWaveband::Radar)
        {
            Summary = TEXT("S15 留念照（可见光厚霾尚未切换 SAR 雷达）");
            ShowToast(TEXT("✓ 已留存普通照片 · 取证未通过：厚霾遮挡，须切换至「雷达 (SAR)」波段"), false, 3.6f);
        }
        else if (ExposureEV < -0.6f || ExposureEV > 0.9f)
        {
            Summary = FString::Printf(TEXT("S15 留念照（曝光 EV %+.1f 越界）"), ExposureEV);
            ShowToast(FString::Printf(TEXT("✓ 已留存普通照片 · 取证未通过：曝光 EV %+.1f 越界，需调至 [-0.6~+0.9]"), ExposureEV), false, 3.6f);
        }
        else
        {
            bPassed = bMarkSector = true;
            Telemetry.bMissionCompleted = true;
            Summary = FString::Printf(TEXT("P3 土卫六丽姬亚海 SAR 显影通过 · EV %+.1f"), ExposureEV);
            ShowToast(TEXT("✓ P3 土卫六雷达穿透显影通过！已归档至「方舟星碑」"), true, 4.2f);
        }
    }
    else if (CurrentSector == EArkSectorKind::OrionRelay_G04)
    {
        RecomputeG04RelayGraph();
        if (!Telemetry.bG04Connected)
        {
            Summary = FString::Printf(TEXT("G04 留念照（中继尚未连通 · %d 航标）"), Telemetry.G04RelayCount);
            ShowToast(TEXT("✓ 已留存普通照片 · 取证未通过：中继航标尚未绕过暗尘墙连通入口与出口"), false, 3.8f);
        }
        else
        {
            bPassed = bMarkSector = true;
            Telemetry.bMissionCompleted = true;
            Summary = FString::Printf(TEXT("P4 猎户座中继布网通过 · %d 航标 / %d 有效链路"), Telemetry.G04RelayCount, Telemetry.G04ValidEdgeCount);
            ShowToast(TEXT("✓ P4 猎户座暗尘墙中继布网通过！已归档至「方舟星碑」"), true, 4.2f);
        }
    }
    else if (CurrentSector == EArkSectorKind::Lensing_X09)
    {
        if (!Telemetry.bX09PairMatched)
        {
            Summary = TEXT("X09 深场留念照（尚未配对同源引力透镜弧）");
            ShowToast(TEXT("✓ 已留存普通照片 · 取证未通过：请先在深场成功配对同源引力透镜弧（A + B）"), false, 3.8f);
        }
        else
        {
            bPassed = bMarkSector = true;
            Telemetry.bMissionCompleted = true;
            bool bAllFiveActsDone = false;
            int32 DoneActs = 1; // X09 本站刚完成
            if (UGameInstance* GI = GetGameInstance())
            {
                if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                {
                    const bool bAct1 = Survey->IsSectorCompleted(EArkSectorKind::LunarRidge_E06);
                    const bool bAct2 = Survey->IsSectorCompleted(EArkSectorKind::SaturnIce_K09) && Survey->IsSectorCompleted(EArkSectorKind::TitanRadar_S15);
                    const bool bAct3 = Survey->IsG02BaselineCompleted();
                    const bool bAct4 = Survey->IsSectorCompleted(EArkSectorKind::OrionRelay_G04);
                    DoneActs = (bAct1 ? 1 : 0) + (bAct2 ? 1 : 0) + (bAct3 ? 1 : 0) + (bAct4 ? 1 : 0) + 1;
                    bAllFiveActsDone = (bAct1 && bAct2 && bAct3 && bAct4);
                }
            }
            Summary = FString::Printf(TEXT("P5 SMACS 0723 引力透镜配对通过（%s + %s）"), *X09SelectedA, *X09SelectedB);
            if (bAllFiveActsDone)
            {
                ShowToast(TEXT("★ 五幕主线全齐 · P5 引力透镜配对通过！已正式封存「宇宙星碑」"), true, 5.0f);
            }
            else
            {
                ShowToast(FString::Printf(TEXT("✓ 本站 P5 引力透镜同源弧配对完成！（核心主线 %d/5 幕 · 集齐五幕后封存「宇宙星碑」）"), DoneActs), true, 4.5f);
            }
        }
    }
    else if (HasLocalTour() && CurrentSector == EArkSectorKind::SolarSystem_Cruise)
    {
        bRingDiscovery = ActiveSolarBody == EArkSolarBody::S10_Saturn && IsTourDiscoveryInFrame();
        if (bRingDiscovery)
        {
            const UGameInstance* GI = GetGameInstance();
            const auto* Survey = GI ? GI->GetSubsystem<UArkSurveySubsystem>() : nullptr;
            Summary = TEXT("发现明信片 · 土星环面掠影");
            ShowToast(Survey && Survey->HasDiscoveredSaturnRing()
                ? TEXT("已收藏新的土星环面构图") : TEXT("首次发现 · 土星环面掠影"), true, 3.0f);
        }
        else
        {
            Summary = FString::Printf(TEXT("%s · 航行留念照"), *Telemetry.ActiveSolarName);
            ShowToast(TEXT("已收藏航行留念照"), true, 1.5f);
        }
    }
    else if (CurrentSector == EArkSectorKind::SolarSystem_Cruise)
    {
        bPassed = true;
        Summary = FString::Printf(TEXT("%s 轨道摄影 · %.0fmm · EV %+.1f"), *Telemetry.ActiveSolarName, FocalLengthMm, ExposureEV);
        if (UGameInstance* GI = GetGameInstance())
        {
            if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
            {
                Survey->MarkSolarBodyPhotographed(ActiveSolarBody);
                ShowToast(FString::Printf(TEXT("✓ 已打卡 %s（太阳系图鉴 %d/16）并存入星碑"),
                    *Telemetry.ActiveSolarName, Survey->GetPhotographedSolarCount()), true, 3.6f);
            }
        }
    }
    else if (CurrentSector == EArkSectorKind::Galactic_Cruise)
    {
        if (ActiveGalacticBody == EArkGalacticBody::G02_Sirius && Telemetry.bG02BaselineValid)
        {
            bPassed = true;
            Telemetry.bG02Completed = true;
            Summary = FString::Printf(TEXT("P4 天狼双星双基线通过 · 基线 %.1fkm · 交会角 %.1f°"),
                Telemetry.G02BaselineLengthKm, Telemetry.G02IntersectionAngleDeg);
            if (UGameInstance* GI = GetGameInstance())
            {
                if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                {
                    Survey->MarkG02BaselineCompleted();
                }
            }
            ShowToast(TEXT("✓ P4 天狼双星低曝光分离与双基线测绘通过！已归档「方舟星碑」"), true, 4.5f);
        }
        else
        {
            bPassed = true;
            Summary = FString::Printf(TEXT("%s 银河巡航摄影 · %.0fmm · EV %+.1f"), *Telemetry.ActiveGalacticName, FocalLengthMm, ExposureEV);
            if (UGameInstance* GI = GetGameInstance())
            {
                if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                {
                    Survey->MarkGalacticBodyPhotographed(ActiveGalacticBody);
                    ShowToast(FString::Printf(TEXT("✓ 已打卡 %s（银河奇观 %d/12）并存入星碑"),
                        *Telemetry.ActiveGalacticName, Survey->GetPhotographedGalacticCount()), true, 3.6f);
                }
            }
        }
    }
    else if (CurrentSector == EArkSectorKind::Extragalactic_Cruise)
    {
        bPassed = true;
        Summary = FString::Printf(TEXT("%s 河外深空摄影 · %.0fmm · EV %+.1f"), *Telemetry.ActiveExtragalacticName, FocalLengthMm, ExposureEV);
        if (UGameInstance* GI = GetGameInstance())
        {
            if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
            {
                Survey->MarkExtragalacticBodyPhotographed(ActiveExtragalacticBody);
                ShowToast(FString::Printf(TEXT("✓ 已打卡 %s（河外星系 %d/8）并存入星碑"),
                    *Telemetry.ActiveExtragalacticName, Survey->GetPhotographedExtragalacticCount()), true, 3.6f);
            }
        }
    }
    else
    {
        bPassed = true;
        Summary = FString::Printf(TEXT("深空自由摄影 · %.0fmm · EV %+.1f"), FocalLengthMm, ExposureEV);
        ShowToast(TEXT("✓ 已存入「方舟星碑」（可一键复拍还原机位）"), true, 3.0f);
    }

    FArkPhotoReplayRecord Record;
    Record.SectorMapPath = UArkSurveySubsystem::GetMapPathForSector(CurrentSector);
    Record.SectorLabel = (CurrentSector == EArkSectorKind::SolarSystem_Cruise)
        ? Telemetry.ActiveSolarName
        : ((CurrentSector == EArkSectorKind::Galactic_Cruise)
            ? Telemetry.ActiveGalacticName
            : ((CurrentSector == EArkSectorKind::Extragalactic_Cruise) ? Telemetry.ActiveExtragalacticName : Telemetry.SectorTitle));
    Record.TimestampText = FDateTime::Now().ToString(TEXT("%H:%M:%S"));
    Record.SummaryText = Summary;
    Record.CameraMode = CameraMode;
    Record.CameraLocation = GetActorLocation();
    Record.CameraRotation = GetActorRotation();
    Record.OrbitFocus = OrbitFocus;
    Record.OrbitDistance = OrbitDistance;
    Record.OrbitYaw = OrbitYaw;
    Record.OrbitPitch = OrbitPitch;
    Record.FocalLengthMm = FocalLengthMm;
    Record.FOVDeg = FovFromFocalMm(FocalLengthMm);
    Record.Waveband = Waveband;
    Record.ExposureEV = ExposureEV;
    Record.StarfieldBrightness = StarfieldBrightness;
    Record.HabitatLightIntensity = HabitatLightIntensity;
    if (CurrentSector == EArkSectorKind::SolarSystem_Cruise) Record.ActiveBodyIndex = static_cast<int32>(ActiveSolarBody);
    else if (CurrentSector == EArkSectorKind::Galactic_Cruise) Record.ActiveBodyIndex = static_cast<int32>(ActiveGalacticBody);
    else if (CurrentSector == EArkSectorKind::Extragalactic_Cruise) Record.ActiveBodyIndex = static_cast<int32>(ActiveExtragalacticBody);
    Record.bSurveyPassed = bPassed;
    Record.bSaturnRingDiscovery = bRingDiscovery;
    if (HasLocalTour())
    {
        Record.bHasTourPose = true;
        Record.TourShipLocation = ShipLocation;
        Record.TourShipYaw = ShipYaw;
    }

    if (UGameInstance* GI = GetGameInstance())
    {
        if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
        {
            Survey->RecordPhoto(Record);
            if (bMarkSector)
            {
                Survey->MarkSectorCompleted(CurrentSector);
            }
        }
    }

    const FString FileName = FPaths::Combine(
        FPaths::ProjectSavedDir(),
        TEXT("Screenshots"),
        FString::Printf(TEXT("ArkPhoto_%s_%s.png"), *FDateTime::Now().ToString(TEXT("%Y%m%d_%H%M%S")),
            *FGuid::NewGuid().ToString(EGuidFormats::Digits))
    );
    FScreenshotRequest::RequestScreenshot(FileName, false, false);
}

void AArkCameraPawn::ResetActiveViewToInitial()
{
    if (!InitialView.bValid)
    {
        ResetToSectorDefault();
        return;
    }

    ZoomHoldAxis = 0.0f;
    if (HasLocalTour())
    {
        CameraMode = EArkCameraMode::OrbitInspect;
        bTourLookAdjusted = false;
        SetTourShipPose(ShipLocation, ShipYaw);
        const FRotator Angles = GetTourCameraAngles(ShipLocation, ShipYaw);
        OrbitYaw = TargetOrbitYaw = Angles.Yaw;
        OrbitPitch = TargetOrbitPitch = Angles.Pitch;
        MinOrbitDistance = 100.0f;
        MaxOrbitDistance = 5000000000.0f;
        OrbitDistance = TargetOrbitDistance = HasDeepPath()
            ? (HullBeamCm > 0.0f ? HullBeamCm * 2.45f : 180000.0f) : InitialView.OrbitDistance;
        FocalLengthMm = HasDeepPath() ? 36.0f : InitialView.FocalLengthMm;
        UpdateOrbitCamera(1.0f);
        ApplyOpticsSettings();
        ShowToast(TEXT("已恢复跟舰视角"), true, 1.5f);
        return;
    }
    MoveStick = FVector2D::ZeroVector;
    AltitudeAxis = 0.0f;
    ShipVelocity = FVector::ZeroVector;
    FlightVelocity = FVector::ZeroVector;
    ShipRollBank = 0.0f;

    CameraMode = InitialView.CameraMode;
    ShipLocation = InitialView.ShipLocation;
    ShipYaw = ShipTargetYaw = InitialView.ShipYaw;
    if (MoonshipPivotActor)
    {
        MoonshipPivotActor->SetActorLocationAndRotation(ShipLocation, FRotator(0.0f, ShipYaw, 0.0f));
    }

    OrbitFocus = InitialView.OrbitFocus;
    LegacyRegionWeight = 0.0f;
    ComputeBodyOrbitLimits(MinOrbitDistance, MaxOrbitDistance);
    OrbitDistance = TargetOrbitDistance = FMath::Clamp(InitialView.OrbitDistance, MinOrbitDistance, MaxOrbitDistance);
    OrbitYaw = TargetOrbitYaw = InitialView.OrbitYaw;
    OrbitPitch = TargetOrbitPitch = FMath::Clamp(InitialView.OrbitPitch, -85.0f, 85.0f);
    FlightYaw = InitialView.CameraRotation.Yaw;
    FlightPitch = InitialView.CameraRotation.Pitch;
    FocalLengthMm = InitialView.FocalLengthMm;
    ExposureEV = InitialView.ExposureEV;
    Waveband = InitialView.Waveband;

    if (CameraMode == EArkCameraMode::OrbitInspect || CameraMode == EArkCameraMode::OrbitBody)
    {
        UpdateOrbitCamera(1.0f);
    }
    else
    {
        SetActorLocationAndRotation(InitialView.CameraLocation, InitialView.CameraRotation);
    }
    UpdateSkyDomeTransform();
    ApplyOpticsSettings();
    ShowToast(TEXT("↺ 已一键还原初始视角"), true, 2.0f);
}

void AArkCameraPawn::ResetToSectorDefault()
{
    ConfigureForCurrentSector();
    ShowToast(TEXT("已复位星舰位置、视角与航区状态"), true, 2.0f);
}

void AArkCameraPawn::ApplyReplayRecord(const FArkPhotoReplayRecord& Record)
{
    if (CurrentSector == EArkSectorKind::SolarSystem_Cruise && Record.ActiveBodyIndex >= 0 && Record.ActiveBodyIndex <= 16)
    {
        WarpToSolarBody(static_cast<EArkSolarBody>(Record.ActiveBodyIndex));
    }
    else if (CurrentSector == EArkSectorKind::Galactic_Cruise && Record.ActiveBodyIndex >= 0 && Record.ActiveBodyIndex < 12)
    {
        WarpToGalacticBody(static_cast<EArkGalacticBody>(Record.ActiveBodyIndex));
    }
    else if (CurrentSector == EArkSectorKind::Extragalactic_Cruise && Record.ActiveBodyIndex >= 0 && Record.ActiveBodyIndex < 8)
    {
        WarpToExtragalacticBody(static_cast<EArkExtragalacticBody>(Record.ActiveBodyIndex));
    }
    if (Record.bHasTourPose && HasDeepPath()) BeginDeepTour();

    if (HasLocalTour())
    {
        if (Record.bHasTourPose)
        {
            RestoreTourAt(Record.TourShipLocation, Record.TourShipYaw);
        }
        else
        {
            SuspendLocalTour();
        }
    }
    CameraMode = Record.CameraMode;
    if (CameraMode == EArkCameraMode::OrbitBody || CameraMode == EArkCameraMode::OrbitInspect)
    {
        ComputeBodyOrbitLimits(MinOrbitDistance, MaxOrbitDistance);
    }
    OrbitFocus = Record.OrbitFocus;
    OrbitDistance = TargetOrbitDistance = FMath::Clamp(Record.OrbitDistance, MinOrbitDistance, MaxOrbitDistance);
    RestoreRegionView(Record);
    OrbitYaw = TargetOrbitYaw = Record.OrbitYaw;
    OrbitPitch = TargetOrbitPitch = FMath::Clamp(Record.OrbitPitch, -85.0f, 85.0f);
    FlightYaw = Record.CameraRotation.Yaw;
    FlightPitch = Record.CameraRotation.Pitch;
    FocalLengthMm = FMath::Clamp(Record.FocalLengthMm, 18.0f, 200.0f);
    Waveband = Record.Waveband;
    ExposureEV = FMath::Clamp(Record.ExposureEV, -2.5f, 2.5f);
    StarfieldBrightness = FMath::Clamp(Record.StarfieldBrightness, 0.2f, 5.0f);
    SetHabitatLightIntensity(Record.HabitatLightIntensity);

    if (CameraMode == EArkCameraMode::OrbitInspect || CameraMode == EArkCameraMode::OrbitBody) UpdateOrbitCamera(1.0f);
    else SetActorLocationAndRotation(Record.CameraLocation, Record.CameraRotation);
    UpdateSkyDomeTransform();
    ApplyOpticsSettings();
    ShowToast(FString::Printf(TEXT("已还原旧照机位与光影（%.0fmm · EV %+.1f · 廊灯 %.0f）"), FocalLengthMm, ExposureEV, HabitatLightIntensity), true, 3.2f);
}

void AArkCameraPawn::ShowToast(const FString& Message, bool bSuccess, float DurationSec)
{
    Telemetry.ToastMessage = Message;
    Telemetry.bToastIsSuccess = bSuccess;
    Telemetry.ToastRemainingSec = DurationSec;
}
