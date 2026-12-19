#pragma once

#include "CoreMinimal.h"
#include "ArkVoyageTypes.generated.h"

UENUM(BlueprintType)
enum class EArkSectorKind : uint8
{
    Mooring_E04 UMETA(DisplayName = "E04 Near-Earth Mooring"),
    LunarRidge_E06 UMETA(DisplayName = "E06 Lunar Ridge"),
    SaturnIce_K09 UMETA(DisplayName = "K09 Saturn Ice Field"),
    RigCheck_V7 UMETA(DisplayName = "V7 Rig Check"),
    SolarSystem_Cruise UMETA(DisplayName = "Solar System 16 Bodies"),
    Galactic_Cruise UMETA(DisplayName = "Milky Way 12 Wonders"),
    Extragalactic_Cruise UMETA(DisplayName = "Extragalactic 8 Galaxies"),
    TitanRadar_S15 UMETA(DisplayName = "S15 Titan K25 Radar"),
    OrionRelay_G04 UMETA(DisplayName = "G04 Orion Dust Relay"),
    Lensing_X09 UMETA(DisplayName = "X09 SMACS 0723 Lensing"),
    Unknown UMETA(DisplayName = "Unknown")
};

UENUM(BlueprintType)
enum class EArkSolarBody : uint8
{
    S01_Sun = 0,
    S02_Mercury = 1,
    S03_Venus = 2,
    S04_Earth = 3,
    S05_Moon = 4,
    S06_Mars = 5,
    S07_Jupiter = 6,
    S08_Io = 7,
    S09_Europa = 8,
    S10_Saturn = 9,
    S11_Uranus = 10,
    S12_Neptune = 11,
    S13_Triton = 12,
    S14_Enceladus = 13,
    S15_Titan = 14,
    S16_Pluto = 15,
    S00_Overview = 16
};

UENUM(BlueprintType)
enum class EArkGalacticBody : uint8
{
    G01_Proxima = 0,
    G02_Sirius = 1,
    G03_Pleiades = 2,
    G04_OrionM42 = 3,
    G05_CrabM1 = 4,
    G06_RingM57 = 5,
    G07_M13 = 6,
    G08_Pillars = 7,
    G09_Horsehead = 8,
    G10_Homunculus = 9,
    G11_HLTau = 10,
    G12_SgrA = 11
};

UENUM(BlueprintType)
enum class EArkExtragalacticBody : uint8
{
    X01_Andromeda = 0,
    X02_Whirlpool = 1,
    X03_Needle = 2,
    X04_CigarM82 = 3,
    X05_LMC = 4,
    X06_Antennae = 5,
    X07_CentaurusA = 6,
    X09_SMACS0723 = 7
};

UENUM(BlueprintType)
enum class EArkCameraMode : uint8
{
    OrbitInspect UMETA(DisplayName = "Orbit Ship"),
    ProbeFlight UMETA(DisplayName = "Free Flight"),
    OrbitBody UMETA(DisplayName = "Orbit Celestial Body")
};

UENUM(BlueprintType)
enum class EArkWaveband : uint8
{
    Visible = 0,
    Infrared = 1,
    Radar = 2,
    Radio = 3
};

UENUM(BlueprintType)
enum class EArkResolutionPreset : uint8
{
    Native100 = 0,
    High85 = 1,
    Standard75 = 2,
    Saver60 = 3
};

USTRUCT(BlueprintType)
struct FArkPhotoReplayRecord
{
    GENERATED_BODY()

    // 旧版星碑只记录机位，保留空编号、零序号，不猜测同秒照片的对应关系。
    FString PhotoId;
    int32 Sequence = 0;
    FString ImageName;

    UPROPERTY(BlueprintReadOnly)
    FString SectorMapPath;

    UPROPERTY(BlueprintReadOnly)
    FString SectorLabel;

    UPROPERTY(BlueprintReadOnly)
    FString TimestampText;

    UPROPERTY(BlueprintReadOnly)
    FString SummaryText;

    UPROPERTY(BlueprintReadOnly)
    EArkCameraMode CameraMode = EArkCameraMode::OrbitInspect;

    UPROPERTY(BlueprintReadOnly)
    FVector CameraLocation = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    FRotator CameraRotation = FRotator::ZeroRotator;

    UPROPERTY(BlueprintReadOnly)
    FVector OrbitFocus = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    float OrbitDistance = 175000.0f;

    UPROPERTY(BlueprintReadOnly)
    float OrbitYaw = -126.0f;

    UPROPERTY(BlueprintReadOnly)
    float OrbitPitch = -22.0f;

    UPROPERTY(BlueprintReadOnly)
    float FocalLengthMm = 42.0f;

    UPROPERTY(BlueprintReadOnly)
    float FOVDeg = 46.0f;

    UPROPERTY(BlueprintReadOnly)
    EArkWaveband Waveband = EArkWaveband::Visible;

    UPROPERTY(BlueprintReadOnly)
    float ExposureEV = 0.55f;

    UPROPERTY(BlueprintReadOnly)
    float StarfieldBrightness = 0.52f;

    UPROPERTY(BlueprintReadOnly)
    float HabitatLightIntensity = 18.0f;

    UPROPERTY(BlueprintReadOnly)
    int32 ActiveBodyIndex = -1;

    UPROPERTY(BlueprintReadOnly)
    bool bSurveyPassed = false;

    bool bSaturnRingDiscovery = false;
    bool bHasTourPose = false;
    FVector TourShipLocation = FVector::ZeroVector;
    float TourShipYaw = 0.0f;
};

struct FArkSurveyTelemetry
{
    EArkSectorKind Sector = EArkSectorKind::Unknown;
    FString SectorTitle;
    FString ObjectiveHint;
    bool bTargetInFrame = false;
    bool bLineOfSightClear = false;
    bool bE06StartedOccluded = false;
    float E06LateralMeters = 0.0f;
    bool bK09GateEnterPassed = false;
    bool bK09GateExitPassed = false;
    bool bK09FractureAimed = false;
    float TargetDistanceMeters = -1.0f;
    FString AimedMaterialName;

    // 太阳系 16 天体漫游状态
    EArkSolarBody ActiveSolarBody = EArkSolarBody::S00_Overview;
    FString ActiveSolarName;
    FString ActiveSolarFact;

    // 银河系 12 奇观漫游 + G02 天狼双星双基线测绘状态
    EArkGalacticBody ActiveGalacticBody = EArkGalacticBody::G12_SgrA;
    FString ActiveGalacticName;
    FString ActiveGalacticFact;
    int32 G02BaselineCount = 0;
    float G02BaselineLengthKm = 0.0f;
    float G02IntersectionAngleDeg = 0.0f;
    bool bG02ExposureValid = false;
    bool bG02SiriusBInFrame = false;
    bool bG02BaselineValid = false;
    bool bG02Completed = false;

    // 河外星系 8 大星系漫游状态
    EArkExtragalacticBody ActiveExtragalacticBody = EArkExtragalacticBody::X01_Andromeda;
    FString ActiveExtragalacticName;
    FString ActiveExtragalacticFact;

    // P3 土卫六雷达穿透显影状态
    bool bS15WavebandValid = false;
    bool bS15ExposureValid = false;
    bool bS15LakeInFrame = false;

    // P4 猎户座暗尘墙中继布网状态
    int32 G04RelayCount = 0;
    int32 G04ValidEdgeCount = 0;
    bool bG04Connected = false;

    // P5 SMACS 0723 引力透镜同源弧配对状态
    FString X09AimedArcId;
    FString X09FirstArcId;
    FString X09SecondArcId;
    bool bX09PairMatched = false;
    FString X09SpectrumHint;

    bool bMissionCompleted = false;
    FString ToastMessage;
    bool bToastIsSuccess = false;
    float ToastRemainingSec = 0.0f;
};
