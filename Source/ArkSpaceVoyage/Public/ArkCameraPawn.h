#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "ArkVoyageTypes.h"
#include "ArkCabinStop.h"
#include "ArkCameraPawn.generated.h"

class UCameraComponent;
class USpotLightComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;

struct FArkDeepPath;
struct FArkCabin;

struct FArkX09ArcEntry
{
    TWeakObjectPtr<AActor> Actor;
    FString ArcId;
    FString Group;
};

enum class EArkLocalTour : uint8
{
    Inactive, Cruising, Manual, Hovering, Rejoining, Arrived, Entering
};

struct FArkInitialViewSnapshot
{
    bool bValid = false;
    EArkCameraMode CameraMode = EArkCameraMode::OrbitBody;
    FVector OrbitFocus = FVector::ZeroVector;
    float OrbitDistance = 172000.0f;
    float OrbitYaw = -124.0f;
    float OrbitPitch = -23.0f;
    FVector ShipLocation = FVector::ZeroVector;
    float ShipYaw = 0.0f;
    FVector CameraLocation = FVector::ZeroVector;
    FRotator CameraRotation = FRotator::ZeroRotator;
    float FocalLengthMm = 42.0f;
    float ExposureEV = 0.25f;
    EArkWaveband Waveband = EArkWaveband::Visible;
    int32 ActiveSunBand = 0;
};

UCLASS()
class ARKSPACEVOYAGE_API AArkCameraPawn : public APawn
{
    GENERATED_BODY()

public:
    AArkCameraPawn();

    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

    UFUNCTION(BlueprintPure, Category = "ArkInterior")
    bool IsAboard() const { return Cabin.IsValid(); }
    UFUNCTION(BlueprintPure, Category = "ArkInterior")
    bool CanBoard() const;
    UFUNCTION(BlueprintCallable, Category = "ArkInterior")
    void ToggleBoarding();
    UFUNCTION(BlueprintCallable, Category = "ArkInterior")
    void UseCabin();

    UFUNCTION(BlueprintCallable, Category = "ArkInterior")
    void ToggleCabinGuide();
    UFUNCTION(BlueprintPure, Category = "ArkInterior")
    bool CabinGuideOpen() const;
    UFUNCTION(BlueprintCallable, Category = "ArkInterior")
    bool VisitCabin(EArkCabinStop Stop);
    UFUNCTION(BlueprintPure, Category = "ArkInterior")
    bool CanInspectSuit() const;
    UFUNCTION(BlueprintPure, Category = "ArkInterior")
    bool InspectingSuit() const;
    UFUNCTION(BlueprintCallable, Category = "ArkInterior")
    void ToggleSuitView();
    UFUNCTION(BlueprintCallable, Category = "ArkInterior")
    void AimSuit(float Degrees);
    FString CabinGuideLabel() const;

    UFUNCTION(BlueprintPure, Category = "ArkInterior")
    FString DeckName() const;
    UFUNCTION(BlueprintPure, Category = "ArkInterior")
    FString CabinAction() const;
    UFUNCTION(BlueprintPure, Category = "ArkInterior")
    FString CabinTip() const;
    FString RoutePhase() const;
    float LiftFade() const;

    // 触控与镜头控制
    UFUNCTION(BlueprintCallable, Category = "ArkCamera")
    void AddOrbitOrLookInput(float DeltaYawDeg, float DeltaPitchDeg);
    void ApplyPinchZoomFactor(float PinchRatio);
    void AdjustZoomStep(float StepSign);
    void SetContinuousZoomInput(float Axis);
    UFUNCTION(BlueprintCallable, Category = "ArkCamera")
    void SetMoveStickInput(const FVector2D& StickXY);
    UFUNCTION(BlueprintCallable, Category = "ArkCamera")
    void SetAltitudeInput(float VerticalAxis);
    UFUNCTION(BlueprintCallable, Category = "ArkCamera")
    void TriggerEmergencyBrake();

    UFUNCTION(BlueprintPure, Category = "ArkTour")
    bool HasLocalTour() const { return TourState != EArkLocalTour::Inactive; }
    UFUNCTION(BlueprintPure, Category = "ArkTour")
    bool IsLocalTourCruising() const;
    UFUNCTION(BlueprintPure, Category = "ArkTour")
    FString GetTourActionLabel() const;
    UFUNCTION(BlueprintCallable, Category = "ArkTour")
    void ActivateTourAction();
    UFUNCTION(BlueprintCallable, Category = "ArkTour")
    void SuspendLocalTour();
    UFUNCTION(BlueprintPure, Category = "ArkTour")
    float GetTourProgress() const { return TourProgress; }
    UFUNCTION(BlueprintPure, Category = "ArkTour")
    FVector GetTourShipLocation() const { return ShipLocation; }
    UFUNCTION(BlueprintPure, Category = "ArkTour")
    bool IsTourDiscoveryInFrame() const;
    void RestoreTourAt(const FVector& Location, float Yaw);
    bool HasDeepPath() const { return GetDeepPath() != nullptr; }
    FString GetDeepActionLabel() const;
    UFUNCTION(BlueprintCallable, Category = "ArkTour")
    void BeginDeepTour();
    bool HasRegionView() const;
    FString GetRegionActionLabel() const;
    void ToggleRegionView();

    // 视角模式：绕天体360° / 锁定星舰 / 自由视角
    void ToggleCameraMode();
    void SetCameraMode(EArkCameraMode NewMode);
    EArkCameraMode GetCameraMode() const { return CameraMode; }
    bool IsCameraLockedToShip() const { return CameraMode == EArkCameraMode::OrbitInspect; }
    bool IsOrbitingBody() const { return CameraMode == EArkCameraMode::OrbitBody; }
    bool SupportsBodyOrbit() const
    {
        return CurrentSector == EArkSectorKind::Mooring_E04
            || (CurrentSector == EArkSectorKind::SolarSystem_Cruise && ActiveSolarBody != EArkSolarBody::S00_Overview)
            || CurrentSector == EArkSectorKind::Galactic_Cruise
            || CurrentSector == EArkSectorKind::Extragalactic_Cruise;
    }
    bool SupportsShipLockToggle() const
    {
        return CurrentSector == EArkSectorKind::Mooring_E04
            || CurrentSector == EArkSectorKind::SolarSystem_Cruise
            || CurrentSector == EArkSectorKind::Galactic_Cruise
            || CurrentSector == EArkSectorKind::Extragalactic_Cruise
            || CurrentSector == EArkSectorKind::RigCheck_V7;
    }

    // S01 太阳源工程三波段忠实切换（0=AIA 171Å 热日冕，1=HMI 光球黑子，2=AIA 304Å 色球日珥）
    UFUNCTION(BlueprintCallable, Category = "ArkSolar")
    void SetSunBand(int32 BandIndex);
    int32 GetSunBand() const { return ActiveSunBand; }

    // 太阳系全景与 16 天体即时轨道跃迁
    UFUNCTION(BlueprintCallable, Category = "ArkSolar")
    void WarpToSolarBody(EArkSolarBody TargetBody);
    UFUNCTION(BlueprintCallable, Category = "ArkSolar")
    void StepSolarBody(int32 Delta);
    EArkSolarBody GetActiveSolarBody() const { return ActiveSolarBody; }

    // 银河系 12 奇观即时跃迁 + G02 天狼双星双基线测绘
    UFUNCTION(BlueprintCallable, Category = "ArkGalactic")
    void WarpToGalacticBody(EArkGalacticBody TargetBody);
    UFUNCTION(BlueprintCallable, Category = "ArkGalactic")
    void StepGalacticBody(int32 Delta);
    EArkGalacticBody GetActiveGalacticBody() const { return ActiveGalacticBody; }
    void RecordG02BaselineStation();
    void ClearG02BaselineStations();

    // 河外星系 8 大星系即时跃迁
    UFUNCTION(BlueprintCallable, Category = "ArkExtragalactic")
    void WarpToExtragalacticBody(EArkExtragalacticBody TargetBody);
    UFUNCTION(BlueprintCallable, Category = "ArkExtragalactic")
    void StepExtragalacticBody(int32 Delta);
    EArkExtragalacticBody GetActiveExtragalacticBody() const { return ActiveExtragalacticBody; }

    // P4 猎户座中继航标投放与撤销
    void DeployG04RelayBeacon();
    void UndoG04RelayBeacon();
    void ClearG04RelayBeacons();

    // P5 SMACS 0723 引力透镜同源弧选点与配对
    void SelectAimedX09Arc();
    void TrySelectX09ArcAtScreenPos(const FVector2D& ScreenPos);
    void ClearX09ArcSelection();

    // 光学控制
    void CycleFocalLength();
    void SetFocalLengthMm(float NewFocalMm);
    float GetFocalLengthMm() const { return FocalLengthMm; }

    void CycleWaveband();
    void SetWaveband(EArkWaveband NewBand);
    EArkWaveband GetWaveband() const { return Waveband; }

    void AdjustExposureEV(float DeltaEV);
    void SetExposureEV(float NewEV);
    float GetExposureEV() const { return ExposureEV; }

    void AdjustStarfieldBrightness(float Delta);
    void SetStarfieldBrightness(float Brightness);
    void CycleStarfieldBrightness();
    float GetStarfieldBrightness() const { return StarfieldBrightness; }

    void CycleHabitatLightIntensity();
    void SetHabitatLightIntensity(float NewIntensity);
    float GetHabitatLightIntensity() const { return HabitatLightIntensity; }

    void ToggleProbeLight();
    bool IsProbeLightOn() const { return bProbeLightOn; }

    // 摄影取证、一键还原初始视角、航区复位与星碑复拍
    UFUNCTION(BlueprintCallable, Category = "ArkCamera")
    void CaptureShutterPhoto();
    UFUNCTION(BlueprintCallable, Category = "ArkCamera")
    void ResetActiveViewToInitial();
    void ResetToSectorDefault();
    void ApplyReplayRecord(const FArkPhotoReplayRecord& Record);

    // 状态查询（供 Slate HUD 读取）
    const FArkSurveyTelemetry& GetTelemetry() const { return Telemetry; }
    float GetOrbitDistanceMeters() const { return OrbitDistance / 100.0f; }
    float GetZoomNormalized() const;
    void SetZoomNormalized(float Alpha);
    float GetShutterFlashAlpha() const { return ShutterFlashAlpha; }

    UFUNCTION(BlueprintCallable, Category = "ArkCamera")
    void SetInspectDistanceInstant(float DistanceCm, float YawDeg, float PitchDeg);

    void ShowHudToast(const FString& Message, bool bSuccess = true, float DurationSec = 2.6f) { ShowToast(Message, bSuccess, DurationSec); }

private:
    TSharedPtr<FArkCabin> Cabin;
    void WalkCabin(float DeltaSeconds);
    void TurnCabin(float Yaw, float Pitch);
    void LeaveCabin();
    bool BuildStellarLayer(const FString& Code, const FVector& Center, const FQuat& Rotation);

    UPROPERTY(Transient)
    TObjectPtr<class UProceduralMeshComponent> StellarLayer;

    UPROPERTY(Transient)
    TObjectPtr<class UProceduralMeshComponent> PreviousStarLayer;

    TSharedPtr<struct FStreamableHandle> RegionStarPreload;

    void PrepareRegionView(AActor* Body);
    void UpdateRegionView(float DeltaSeconds);
    void RestoreRegionView(const FArkPhotoReplayRecord& Record);

    UPROPERTY(Transient)
    TObjectPtr<class UMaterialInstanceDynamic> RegionVolume;

    UPROPERTY(Transient)
    TObjectPtr<class UMaterialInstanceDynamic> RegionStars;

    FVector RegionOffset = FVector::ZeroVector;
    float RegionScale = 0.0f;
    float RegionWeight = -1.0f;
    FVector LegacyRegionFocus = FVector::ZeroVector;
    float LegacyRegionDistance = 0.0f;
    float LegacyRegionWeight = 0.0f;

    const FArkDeepPath* GetDeepPath() const;
    FVector DeepPoint(const FVector& Local) const;
    void LeaveDeepTour();
    void StartLocalTour();
    void UpdateLocalTour(float DeltaSeconds);
    FVector TourPoint(float Progress) const;
    FVector TourRingPoint() const;
    FRotator GetTourCameraAngles(const FVector& Location, float HullYaw) const;
    FString GetTourHint() const;
    void SetTourShipPose(const FVector& Location, float Yaw);
    float ClosestTourProgress(float MinProgress) const;
    EArkLocalTour TourState = EArkLocalTour::Inactive;
    float TourProgress = 0.0f;
    float TourBrakeTime = 0.0f;
    FVector TourRejoinStart = FVector::ZeroVector;
    float TourRejoinTime = 0.0f;
    float TourRejoinDuration = 0.0f;
    FQuat TourFrame = FQuat::Identity;
    bool bTourStickHeld = false;
    bool bTourAltitudeHeld = false;
    bool bTourManualHintShown = false;
    bool bTourLookAdjusted = false;
    void ConfigureForCurrentSector();
    void FindSectorAnchors();
    void BindMoonshipHierarchy();
    void ResetMoonshipTransform();
    void CacheSkyMaterial();
    void UpdateSkyDomeTransform();
    void UpdateActiveBodyIsolation();
    void CaptureInitialViewSnapshot();
    void UpdateMoonshipFlight(float DeltaSeconds);
    static float GetHullYaw(const FVector& Direction);
    void UpdateDriveGlow(float DeltaSeconds);
    void UpdateOrbitCamera(float DeltaSeconds);
    void UpdateProbeFlight(float DeltaSeconds);
    void UpdateSurveyTelemetry(float DeltaSeconds);
    void ComputeBodyOrbitLimits(float& OutMinCm, float& OutMaxCm) const;
    void UpdateS15RadarMaterials(float DeltaSeconds);
    void RecomputeG04RelayGraph();
    void ClearG04VisualLinks();
    void SpawnG04Beam(const FVector& A, const FVector& B, UMaterialInterface* Mat, float ThicknessCm);
    void UpdateX09AimAndVisuals();
    void SelectX09ArcById(const FString& ArcId);
    void ApplyOpticsSettings();
    void ShowToast(const FString& Message, bool bSuccess, float DurationSec = 3.5f);
    void ShowBoundaryWarning(const FString& Message);

    // 使用当前舰型的船壳检查移动和转向时的泊位净空。
    bool SweepMoonshipHull(const FVector& FromLoc, const FVector& ToLoc, float YawDeg, float& OutHitTime, FVector& OutHitNormal) const;
    bool IsMoonshipHullOverlapping(const FVector& TestLoc, float YawDeg) const;
    FVector ClampToOrbitalEnvelope(const FVector& Pos, float ClearanceCm, FVector& InOutVelocity, bool& OutHitAtmos, bool& OutHitOuter);

    bool EvaluateE06EarthDisc(bool& OutInSafeFrame, bool& OutAllClear, int32& OutRidgeHits) const;
    bool EvaluateK09FractureAim(FString& OutMaterialName, float& OutDistanceMeters, bool& OutHitMainShard) const;
    bool EvaluateS15LakeInFrame() const;
    bool EvaluateG02SiriusBInFrame() const;
    void RebuildG02BaselineVisuals();
    AActor* FindActorWithTag(FName Tag) const;

    UPROPERTY(VisibleAnywhere)
    TObjectPtr<USceneComponent> RootScene;

    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UCameraComponent> ViewCamera;

    UPROPERTY(VisibleAnywhere)
    TObjectPtr<USpotLightComponent> ProbeSpotLight;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> SkyDynamicMaterial;

    UPROPERTY(Transient)
    TObjectPtr<AActor> DeepSpaceSkyActor;

    // 各观测区共用的主舰运动根节点。
    UPROPERTY(Transient)
    TObjectPtr<AActor> MoonshipPivotActor;

    TArray<TWeakObjectPtr<UStaticMeshComponent>> HullCollisionParts;

    float HullBeamCm = 0.0f;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> DriveCoreMaterial;

    float DriveEmission = 0.0f;
    float CruiseEmission = 0.0f;

    EArkSectorKind CurrentSector = EArkSectorKind::Unknown;
    EArkCameraMode CameraMode = EArkCameraMode::OrbitInspect;

    // 星舰航行状态
    FVector ShipLocation = FVector::ZeroVector;
    FVector ShipVelocity = FVector::ZeroVector;
    float ShipYaw = 0.0f;
    float ShipTargetYaw = 0.0f;
    float ShipRollBank = 0.0f;
    FVector ShipLocalFocusOffset = FVector(0.0f, -6500.0f, 1000.0f);

    // 球面环绕状态
    FVector OrbitFocus = FVector::ZeroVector;
    float OrbitDistance = 172000.0f;
    float TargetOrbitDistance = 172000.0f;
    float MinOrbitDistance = 26000.0f;
    float MaxOrbitDistance = 460000.0f;
    float OrbitYaw = -124.0f;
    float TargetOrbitYaw = -124.0f;
    float OrbitPitch = -23.0f;
    float TargetOrbitPitch = -23.0f;

    // 观察机 / 自由视角飞行状态
    FVector2D MoveStick = FVector2D::ZeroVector;
    float AltitudeAxis = 0.0f;
    float ZoomHoldAxis = 0.0f;
    FVector FlightVelocity = FVector::ZeroVector;
    float FlightYaw = 0.0f;
    float FlightPitch = 0.0f;
    float ProbeCollisionRadiusCm = 100.0f;

    // 光学与波段参数
    float FocalLengthMm = 42.0f;
    float DefaultFOVDeg = 46.0f;
    float ExposureEV = 0.55f;
    float DefaultExposureEV = 0.55f;
    float StarfieldBrightness = 0.52f;
    float HabitatLightIntensity = 18.0f;
    EArkWaveband Waveband = EArkWaveband::Visible;
    bool bProbeLightOn = false;
    float ShutterFlashAlpha = 0.0f;

    // 轨道行星边界（E04 地球 / 太阳系 16 天体通用）
    TWeakObjectPtr<AActor> EarthActor;
    TWeakObjectPtr<AActor> OrbitalEarthActor;
    TWeakObjectPtr<AActor> OrbitalCloudActor;
    TArray<TWeakObjectPtr<AActor>> MoonshipActors;
    TArray<TWeakObjectPtr<class UPointLightComponent>> HabitatLightComponents;
    FVector OrbitalEarthCenter = FVector(5313000.0f, 3193000.0f, -155000.0f);
    float OrbitalEarthRadiusCm = 2800000.0f;
    FVector SectorOriginCenter = FVector::ZeroVector;
    float SectorOuterRadiusCm = 3500000.0f;
    bool bHasOrbitalEarth = false;
    float BoundaryWarningCooldown = 0.0f;

    // 太阳系 16 天体锚点表与当前绕行天体中心
    EArkSolarBody ActiveSolarBody = EArkSolarBody::S00_Overview;
    TMap<EArkSolarBody, FVector> SolarBodyCenters;
    TMap<EArkSolarBody, float> SolarBodyRadiiCm;
    FVector CurrentBodyOrbitCenter = FVector::ZeroVector;
    float CurrentBodyOrbitRadiusCm = 2800000.0f;
    int32 ActiveSunBand = 0;
    TWeakObjectPtr<AActor> S01SunGlobeActor;
    TWeakObjectPtr<AActor> S01SunLoops171Actor;
    TWeakObjectPtr<AActor> S01SunLoops304Actor;
    TArray<TWeakObjectPtr<AActor>> SolarBodyActors;
    TArray<TWeakObjectPtr<AActor>> SolarOrreryActors;

    // 银河系 12 奇观锚点表 + G02 天狼双星双基线状态
    EArkGalacticBody ActiveGalacticBody = EArkGalacticBody::G12_SgrA;
    TMap<EArkGalacticBody, FVector> GalacticBodyCenters;
    TMap<EArkGalacticBody, float> GalacticBodyRadiiCm;
    TArray<TWeakObjectPtr<AActor>> GalacticBodyActors;
    TWeakObjectPtr<AActor> G02SiriusAAnchor;
    TWeakObjectPtr<AActor> G02SiriusBAnchor;
    TArray<FVector> G02BaselinePositions;
    UPROPERTY(Transient)
    TArray<TObjectPtr<AActor>> G02VisualActors;

    // 河外星系 8 大星系锚点表
    EArkExtragalacticBody ActiveExtragalacticBody = EArkExtragalacticBody::X01_Andromeda;
    TMap<EArkExtragalacticBody, FVector> ExtragalacticBodyCenters;
    TMap<EArkExtragalacticBody, float> ExtragalacticBodyRadiiCm;
    TArray<TWeakObjectPtr<AActor>> ExtragalacticBodyActors;

    FArkInitialViewSnapshot InitialView;

    // E06 / K09 / RigCheck 锚点
    TWeakObjectPtr<AActor> E06CoveredCamera;
    TWeakObjectPtr<AActor> K09GateEnterActor;
    TWeakObjectPtr<AActor> K09GateExitActor;
    TWeakObjectPtr<AActor> K09PhotoStationActor;
    TWeakObjectPtr<AActor> K09ApproachCamera;
    TWeakObjectPtr<AActor> RigCheckCamera;
    FVector E06StartLocation = FVector::ZeroVector;
    FVector K09SectorCenter = FVector(380.0f, -546.0f, 0.0f);

    // P3 土卫六 K25 雷达显影动态材质与湖心锚点
    TWeakObjectPtr<AActor> S15DefaultCamera;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> K25RadarDynamicMat;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UMaterialInstanceDynamic>> K25HazeDynamicMats;
    TArray<TWeakObjectPtr<AActor>> K25LakeAnchors;
    float S15CurrentHazeOpacity = 0.94f;
    float S15CurrentRadarVis = 0.0f;

    // P4 猎户座 G04 暗尘墙中继布网状态
    TWeakObjectPtr<AActor> G04DefaultCamera;
    TWeakObjectPtr<AActor> G04EntryActor;
    TWeakObjectPtr<AActor> G04ExitActor;
    TArray<FVector> G04RelayPositions;
    UPROPERTY(Transient)
    TArray<TObjectPtr<AActor>> G04RelayBeaconActors;
    UPROPERTY(Transient)
    TArray<TObjectPtr<AActor>> G04LinkBeamActors;

    // P5 SMACS 0723 引力透镜配对状态
    TWeakObjectPtr<AActor> X09DefaultCamera;
    TArray<FArkX09ArcEntry> X09Arcs;
    FVector X09BaseCamLocation = FVector::ZeroVector;
    FString X09SelectedA;
    FString X09SelectedB;
    UPROPERTY(Transient)
    TObjectPtr<AActor> X09MatchBeamActor;

    FArkSurveyTelemetry Telemetry;
};
