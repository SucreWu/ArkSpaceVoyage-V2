#include "ArkCameraPawn.h"

#include "ArkVoyagePlayerController.h"
#include "Camera/CameraComponent.h"
#include "Kismet/GameplayStatics.h"

namespace
{
    constexpr float MoonTourSeconds = 15.0f;
    constexpr float SaturnTourSeconds = 18.0f;
    // 只缩小深空航行时的舰体投影，不改变驾驶速度、相机轨迹和太阳系勘察构图。
    constexpr float DeepHullScale = 0.36f;
    constexpr float DiscoveryProgress = 0.80f;
    constexpr float DiscoveryZoneRadii = 0.18f;
    constexpr float ManualBrakeSeconds = 0.40f;

    FVector PolarPoint(float Radius, float AngleDegrees, float Height)
    {
        const float Angle = FMath::DegreesToRadians(AngleDegrees);
        return FVector(Radius * FMath::Cos(Angle), Radius * FMath::Sin(Angle), Height);
    }
}

// 每条航线以本体半径为单位。四点控制舰位，三点控制观测目标，镜头和舰首允许分开转动。
struct FArkDeepPath
{
    const TCHAR* Name;
    const TCHAR* Action;
    const TCHAR* Phases[3];
    float Seconds;
    FVector Ship[4];
    FVector Aim[3];
};

const FArkDeepPath* AArkCameraPawn::GetDeepPath() const
{
    if (CurrentSector == EArkSectorKind::Extragalactic_Cruise)
    {
        static const FArkDeepPath Andromeda {
            TEXT("仙女座"), TEXT("穿越旋臂"), {TEXT("接近外旋臂"), TEXT("穿过恒星盘"), TEXT("回望星系")}, 24,
            {{0.28,1.46,0.37},{-0.36,0.92,0.10},{-0.91,0.60,-0.51},{-0.59,-1.32,0.54}}, {}
        };
        // M51 的潮汐桥是分层薄盘，始终从盘面上方斜掠，保留伴星系的完整轮廓。
        static const FArkDeepPath Whirlpool {
            TEXT("涡状星系"), TEXT("飞向伴星系"), {TEXT("俯瞰主盘"), TEXT("掠过旋臂末端"), TEXT("抵达伴星系上方")}, 22,
            {{-0.76,-2.09,0.57},{-0.35,-0.81,-0.42},{0.62,-0.58,0.06},{1.12,-1.12,0.79}},
            {{-0.18,0,-0.11},{-0.09,0,0.18},{0.53,-0.07,0.32}}
        };
        static const FArkDeepPath Needle {
            TEXT("针状星系"), TEXT("掠过尘带"), {TEXT("对准盘缘"), TEXT("斜切尘带"), TEXT("抬升看银盘")}, 23,
            {{-1.65,-0.82,0.09},{-0.90,-0.39,0.10},{0.42,-0.46,-0.24},{1.19,-0.86,0.66}},
            {{-0.21,0,0.01},{0,-0.17,0.03},{0.16,0,0}}
        };
        static const FArkDeepPath Cigar {
            TEXT("雪茄星系"), TEXT("穿过星系风"), {TEXT("下方入流"), TEXT("沿星暴盘上升"), TEXT("俯看双极风")}, 22,
            {{0.36,-1.43,-0.94},{-0.06,-0.46,-0.72},{-0.48,-0.22,0.46},{-0.71,-0.91,1.03}},
            {{0,0,-0.19},{0.09,0,0.09},{0,0,0.11}}
        };
        static const FArkDeepPath Tarantula {
            TEXT("蜘蛛星云"), TEXT("飞入气泡壁"), {TEXT("追寻蓝色星团"), TEXT("掠过亮脊"), TEXT("回看空腔")}, 20,
            {{-0.55,-1.66,-0.33},{-0.29,-0.35,0.27},{0.30,-0.10,0.15},{0.72,-1.18,-0.11}},
            {{-0.09,0.05,0.06},{0.14,0.13,0.02},{0,0,0.03}}
        };
        static const FArkDeepPath Antennae {
            TEXT("触须星系"), TEXT("穿越双核"), {TEXT("从北核侧方切入"), TEXT("跟随交叠尘带"), TEXT("回望南核")}, 23,
            {{0.87,-1.62,0.83},{0.31,-0.27,0.53},{-0.54,-0.20,-0.17},{-0.59,-1.30,-0.99}},
            {{0.20,0,0.32},{-0.29,0.06,0.12},{-0.04,0,-0.16}}
        };
        static const FArkDeepPath Centaurus {
            TEXT("半人马座 A"), TEXT("斜穿暗带"), {TEXT("追随斜向尘带"), TEXT("掠过核前尘云"), TEXT("回望星系晕")}, 24,
            {{1.21,-1.43,-0.59},{0.39,-0.65,-0.37},{-0.47,-0.46,0.41},{-1.06,-1.17,0.63}},
            {{0.26,0,-0.14},{0.16,0.12,-0.12},{-0.17,0,0.09}}
        };
        switch (ActiveExtragalacticBody)
        {
        case EArkExtragalacticBody::X01_Andromeda: return &Andromeda;
        case EArkExtragalacticBody::X02_Whirlpool: return &Whirlpool;
        case EArkExtragalacticBody::X03_Needle: return &Needle;
        case EArkExtragalacticBody::X04_CigarM82: return &Cigar;
        case EArkExtragalacticBody::X05_LMC: return &Tarantula;
        case EArkExtragalacticBody::X06_Antennae: return &Antennae;
        case EArkExtragalacticBody::X07_CentaurusA: return &Centaurus;
        default: return nullptr;
        }
    }
    if (CurrentSector != EArkSectorKind::Galactic_Cruise) return nullptr;
    static const FArkDeepPath Orion {
        TEXT("猎户座"), TEXT("飞向梯形四星"), {TEXT("沿电离前沿靠近"), TEXT("探入四星旁的空腔"), TEXT("从尘脊上方离开")}, 23,
        {{-0.89,-1.83,-0.54},{0.48,-0.26,-0.29},{0.62,-0.29,0.32},{-0.25,-1.46,0.72}},
        {{-0.04,0,0},{0.19,-0.06,0.16},{0.02,0,0.04}}
    };
    static const FArkDeepPath Crab {
        TEXT("蟹状星云"), TEXT("穿行星云丝束"), {TEXT("俯冲进入外壳"), TEXT("绕行脉冲星"), TEXT("从另一侧穿出")}, 26,
        {{0.66,-1.68,0.79},{-0.38,-0.81,0.17},{-0.67,0.40,-0.30},{-0.14,1.72,-0.44}},
        {{0,0,0.03},{-0.03,0,-0.07},{-0.09,0.02,0}}
    };
    static const FArkDeepPath Ring {
        TEXT("环状星云"), TEXT("穿越蓝色内腔"), {TEXT("进入环口"), TEXT("贴近内壁"), TEXT("回望白矮星")}, 24,
        {{-0.46,-1.91,0.22},{-0.32,-0.46,-0.18},{0.80,0.25,0.08},{0.35,1.77,0.33}},
        {{0,0.11,0},{-0.08,0.22,0.04},{0,0,0}}
    };
    static const FArkDeepPath Cluster {
        TEXT("武仙座星团"), TEXT("飞越星海"), {TEXT("星团外缘"), TEXT("擦过星核外缘"), TEXT("拉升回望")}, 21,
        {{1.22,0.61,0.52},{0.53,-0.72,0.23},{-0.24,-0.43,-0.14},{-1.22,0.13,0.73}},
        {{0,0,0},{-0.24,0.11,0.06},{0,0,0}}
    };
    static const FArkDeepPath Pillars {
        TEXT("创生之柱"), TEXT("穿过柱间峡谷"), {TEXT("从柱脚切入"), TEXT("沿柱间隙上升"), TEXT("远望柱顶")}, 21,
        {{0.23,-1.64,-0.28},{0.04,-0.54,0.17},{-0.10,-0.28,0.23},{-0.38,-1.11,0.60}},
        {{0.03,0,0.02},{0.01,0.25,0.28},{0,0,0.11}}
    };
    switch (ActiveGalacticBody)
    {
    case EArkGalacticBody::G04_OrionM42: return &Orion;
    case EArkGalacticBody::G05_CrabM1: return &Crab;
    case EArkGalacticBody::G06_RingM57: return &Ring;
    case EArkGalacticBody::G07_M13: return &Cluster;
    case EArkGalacticBody::G08_Pillars: return &Pillars;
    default: return nullptr;
    }
}

FVector AArkCameraPawn::DeepPoint(const FVector& Local) const
{
    const FVector Unit = RegionVolume ? RegionOffset + Local * RegionScale : Local;
    return CurrentBodyOrbitCenter + TourFrame.RotateVector(Unit * CurrentBodyOrbitRadiusCm);
}

FVector AArkCameraPawn::TourPoint(float Progress) const
{
    const float T = FMath::SmoothStep(0.0f, 1.0f, Progress);
    if (const FArkDeepPath* Path = GetDeepPath())
    {
        const float S = 1.0f - T;
        const FVector* P = Path->Ship;
        return DeepPoint(P[0]*(S*S*S) + P[1]*(3*S*S*T) + P[2]*(3*S*T*T) + P[3]*(T*T*T));
    }
    const bool bSaturn = ActiveSolarBody == EArkSolarBody::S10_Saturn;
    // 土星 F 环外缘为 2.326 倍赤道半径，泊位留在环外，掠行中始终高于实际环面。
    const FVector Local = bSaturn
        ? PolarPoint(FMath::Lerp(5.45f, 2.43f, T), FMath::Lerp(-122.0f, -87.0f, T),
            FMath::Lerp(0.72f, 0.20f, T) + 0.16f * FMath::Sin(PI * T))
        : PolarPoint(FMath::Lerp(4.60f, 1.60f, T), FMath::Lerp(-145.0f, -101.0f, T),
            FMath::Lerp(0.82f, 0.22f, T));
    return CurrentBodyOrbitCenter + TourFrame.RotateVector(Local * CurrentBodyOrbitRadiusCm);
}

FVector AArkCameraPawn::TourRingPoint() const
{
    const float T = FMath::SmoothStep(0.0f, 1.0f, DiscoveryProgress);
    // B 环与 A 环之间的卡西尼缝，取实际环带上面向观景区的一段。
    const FVector Local = PolarPoint(1.99f, FMath::Lerp(-122.0f, -87.0f, T), 0.0f);
    return CurrentBodyOrbitCenter + TourFrame.RotateVector(Local * CurrentBodyOrbitRadiusCm);
}

FRotator AArkCameraPawn::GetTourCameraAngles(const FVector& Location, float HullYaw) const
{
    const FRotator Outward = (Location - CurrentBodyOrbitCenter).Rotation();
    if (const FArkDeepPath* Path = GetDeepPath())
    {
        if (CurrentSector != EArkSectorKind::Extragalactic_Cruise ||
            ActiveExtragalacticBody != EArkExtragalacticBody::X01_Andromeda)
        {
            const float T = FMath::SmoothStep(0.0f, 1.0f, TourProgress);
            const float S = 1.0f - T;
            const FVector* A = Path->Aim;
            const FVector Target = DeepPoint(A[0]*(S*S) + A[1]*(2*S*T) + A[2]*(T*T));
            const FRotator Look = (Target - Location).Rotation();
            return FRotator(FMath::Clamp(Look.Pitch, -64.0, 64.0), Look.Yaw - 180.0, 0.0);
        }
        // 留亮核在画面边侧，让出前方尘带。进入薄盘时降低视角，离开时逐步俯视。
        const float Passage = FMath::SmoothStep(0.18f, 0.56f, TourProgress);
        const float Return = FMath::SmoothStep(0.62f, 0.98f, TourProgress);
        const float Offset = 8.0f + 30.0f * Passage - 33.0f * Return;
        const float Pitch = -14.0f + 12.0f * Passage - 18.0f * Return;
        return FRotator(Pitch, Outward.Yaw - Offset, 0.0f);
    }
    const float FromPlanetToStern = FMath::FindDeltaAngleDegrees(float(Outward.Yaw), HullYaw + 90.0f);
    if (HullBeamCm > 0.0f)
    {
        // 起航时略低以露出双层喷口，接近观测区后缓慢抬升，让环带与甲板同时入画。
        const float Reveal = FMath::SmoothStep(0.0f, 0.45f, TourProgress);
        const float TailOffset = FMath::Clamp(FromPlanetToStern * 0.85f, -25.0f, 25.0f);
        const float Elevation = FMath::Clamp(float(Outward.Pitch) * 0.4f + 2.0f, 6.0f, 11.0f) + 7.0f * Reveal;
        return FRotator(-Elevation, Outward.Yaw + TailOffset, 0.0f);
    }
    // 镜头略高于舰尾，同时保留推进器和前方观测目标。
    const float Offset = FMath::Clamp(FromPlanetToStern * 0.65f, -19.0f, 19.0f);
    const float Elevation = FMath::Clamp(float(Outward.Pitch) + 5.0f, 12.0f, 30.0f);
    return FRotator(-Elevation, Outward.Yaw + Offset, 0.0f);
}

void AArkCameraPawn::SetTourShipPose(const FVector& Location, float Yaw)
{
    ShipLocation = Location;
    ShipYaw = ShipTargetYaw = Yaw;
    if (MoonshipPivotActor)
    {
        MoonshipPivotActor->SetActorLocationAndRotation(Location, FRotator(0.0f, Yaw, ShipRollBank));
    }
    if (CameraMode == EArkCameraMode::OrbitInspect)
    {
        OrbitFocus = Location + FRotator(0.0f, Yaw, 0.0f).RotateVector(ShipLocalFocusOffset);
    }
}

FString AArkCameraPawn::GetDeepActionLabel() const
{
    if (const FArkDeepPath* Path = GetDeepPath()) return Path->Action;
    return {};
}

void AArkCameraPawn::BeginDeepTour()
{
    const FArkDeepPath* Path = GetDeepPath();
    if (!Path || HasLocalTour()) return;
    ShipVelocity = FlightVelocity = FVector::ZeroVector;
    ShipRollBank = 0.0f;
    bTourManualHintShown = false;
    LegacyRegionWeight = 0.0f;
    if (MoonshipPivotActor) MoonshipPivotActor->SetActorScale3D(FVector(DeepHullScale));
    StartLocalTour();
    UpdateOrbitCamera(1.0f);
    UpdateSkyDomeTransform();
    ShowToast(FString::Printf(TEXT("%s · %s　推杆接管，松手悬停"), Path->Name, Path->Action), true, 2.8f);
}

void AArkCameraPawn::LeaveDeepTour()
{
    if (!HasLocalTour() || !HasDeepPath()) return;
    SuspendLocalTour();
    if (MoonshipPivotActor) MoonshipPivotActor->SetActorScale3D(FVector::OneVector);
    TourState = EArkLocalTour::Inactive;
    TourProgress = 0.0f;
    ShipLocalFocusOffset = FVector(0.0f, -6500.0f, 1000.0f);
    FocalLengthMm = InitialView.FocalLengthMm;
}

void AArkCameraPawn::StartLocalTour()
{
    TourFrame = FQuat::Identity;
    if (CurrentSector == EArkSectorKind::Extragalactic_Cruise)
    {
        for (const TWeakObjectPtr<AActor>& Body : ExtragalacticBodyActors)
        {
            if (Body.IsValid() && !Body->IsHidden())
            {
                TourFrame = Body->GetActorQuat();
                break;
            }
        }
    }
    else if (CurrentSector == EArkSectorKind::SolarSystem_Cruise && ActiveSolarBody == EArkSolarBody::S10_Saturn)
    {
        for (const TWeakObjectPtr<AActor>& Body : SolarBodyActors)
        {
            if (Body.IsValid() && Body->ActorHasTag(TEXT("SolarBody_S10")))
            {
                // 全部十道环带与土星本体共用关卡中同一倾角和姿态。
                TourFrame = Body->GetActorQuat();
                break;
            }
        }
    }
    CameraMode = EArkCameraMode::OrbitInspect;
    ShipLocalFocusOffset = FVector(0.0f, 0.0f, HullBeamCm > 0.0f ? HullBeamCm * 0.25f : 14500.0f);
    MoveStick = FVector2D::ZeroVector;
    AltitudeAxis = 0.0f;
    ZoomHoldAxis = 0.0f;
    bTourStickHeld = false;
    bTourAltitudeHeld = false;
    bTourLookAdjusted = false;
    TourState = EArkLocalTour::Cruising;
    TourProgress = 0.0f;
    MinOrbitDistance = 100.0f;
    MaxOrbitDistance = 5000000000.0f;
    OrbitDistance = TargetOrbitDistance = HullBeamCm > 0.0f ? HullBeamCm * 2.45f : 180000.0f;
    SetFocalLengthMm(36.0f);
    const FVector Start = TourPoint(0.0f);
    SetTourShipPose(Start, GetHullYaw(TourPoint(0.02f) - Start));
    const FRotator Angles = GetTourCameraAngles(Start, ShipYaw);
    OrbitYaw = TargetOrbitYaw = Angles.Yaw;
    OrbitPitch = TargetOrbitPitch = Angles.Pitch;
}

bool AArkCameraPawn::IsLocalTourCruising() const
{
    return TourState == EArkLocalTour::Cruising || TourState == EArkLocalTour::Rejoining;
}

FString AArkCameraPawn::GetTourActionLabel() const
{
    switch (TourState)
    {
    case EArkLocalTour::Cruising:
    case EArkLocalTour::Rejoining:
    case EArkLocalTour::Manual:
        return TEXT("暂停航行");
    case EArkLocalTour::Hovering:
        return TEXT("续飞");
    case EArkLocalTour::Arrived:
        if (!HasDeepPath()) return TEXT("放出观察机");
        return CurrentSector == EArkSectorKind::Galactic_Cruise ? TEXT("返回天体全景") : TEXT("返回星系全景");
    case EArkLocalTour::Entering:
        return TEXT("观察机出航");
    default:
        return {};
    }
}

void AArkCameraPawn::SuspendLocalTour()
{
    if (!HasLocalTour()) return;
    bTourStickHeld |= !MoveStick.IsNearlyZero();
    bTourAltitudeHeld |= !FMath::IsNearlyZero(AltitudeAxis);
    MoveStick = FVector2D::ZeroVector;
    AltitudeAxis = 0.0f;
    ShipVelocity = FVector::ZeroVector;
    FlightVelocity = FVector::ZeroVector;
    ShipRollBank = 0.0f;
    SetTourShipPose(ShipLocation, ShipYaw);
    if (TourState != EArkLocalTour::Arrived && TourState != EArkLocalTour::Entering)
    {
        TourState = EArkLocalTour::Hovering;
    }
}

float AArkCameraPawn::ClosestTourProgress(float MinProgress) const
{
    float Closest = MinProgress;
    double BestDistance = TNumericLimits<double>::Max();
    for (int32 Index = 0; Index <= 48; ++Index)
    {
        const float Progress = FMath::Lerp(MinProgress, 1.0f, Index / 48.0f);
        const double Distance = FVector::DistSquared(ShipLocation, TourPoint(Progress));
        if (Distance < BestDistance)
        {
            BestDistance = Distance;
            Closest = Progress;
        }
    }
    return Closest;
}

void AArkCameraPawn::RestoreTourAt(const FVector& Location, float Yaw)
{
    if (!HasLocalTour() || Location.ContainsNaN() || !FMath::IsFinite(Yaw)) return;
    const double Radius = FVector::Dist(Location, CurrentBodyOrbitCenter);
    if ((!HasDeepPath() && Radius < CurrentBodyOrbitRadiusCm + 349999.0)
        || Radius > SectorOuterRadiusCm + 1.0) return;
    SuspendLocalTour();
    TourState = EArkLocalTour::Hovering;
    bTourLookAdjusted = true;
    SetTourShipPose(Location, Yaw);
    TourProgress = ClosestTourProgress(0.0f);
}

void AArkCameraPawn::ActivateTourAction()
{
    if (IsLocalTourCruising() || TourState == EArkLocalTour::Manual)
    {
        SuspendLocalTour();
    }
    else if (TourState == EArkLocalTour::Hovering)
    {
        // 只考虑原进度前方的航段。船在当前世界坐标起飞，球面切入保证远侧续飞也不抄近路穿球。
        TourProgress = ClosestTourProgress(TourProgress);
        TourRejoinStart = ShipLocation;
        TourRejoinTime = 0.0f;
        const float Distance = FVector::Dist(ShipLocation, TourPoint(TourProgress));
        TourRejoinDuration = FMath::Clamp(1.0f + Distance / (CurrentBodyOrbitRadiusCm * 0.25f), 1.0f, 18.0f);
        TourState = EArkLocalTour::Rejoining;
    }
    else if (TourState == EArkLocalTour::Arrived)
    {
        if (HasDeepPath())
        {
            if (CurrentSector == EArkSectorKind::Galactic_Cruise) WarpToGalacticBody(ActiveGalacticBody);
            else WarpToExtragalacticBody(ActiveExtragalacticBody);
            return;
        }
        if (AArkVoyagePlayerController* PC = Cast<AArkVoyagePlayerController>(GetController()))
        {
            TourState = EArkLocalTour::Entering;
            PC->SwitchToSector(ActiveSolarBody == EArkSolarBody::S05_Moon
                ? EArkSectorKind::LunarRidge_E06 : EArkSectorKind::SaturnIce_K09);
        }
    }
}

void AArkCameraPawn::UpdateLocalTour(float DeltaSeconds)
{
    if (TourState == EArkLocalTour::Entering) return;
    const bool bDriving = !MoveStick.IsNearlyZero() || !FMath::IsNearlyZero(AltitudeAxis);
    if (bDriving)
    {
        if (TourState != EArkLocalTour::Manual)
        {
            ShipVelocity = FVector::ZeroVector;
            TourState = EArkLocalTour::Manual;
            if (!bTourManualHintShown)
            {
                bTourManualHintShown = true;
                ShowToast(TEXT("松手即悬停，点续飞回到航线"), true, 2.2f);
            }
        }
        TourBrakeTime = 0.0f;
    }
    if (TourState == EArkLocalTour::Manual)
    {
        if (!bDriving)
        {
            const float Remaining = FMath::Max(DeltaSeconds, ManualBrakeSeconds - TourBrakeTime);
            ShipVelocity *= FMath::Max(0.0f, 1.0f - DeltaSeconds / Remaining);
        }
        UpdateMoonshipFlight(FMath::Min(DeltaSeconds, 0.05f));
        if (!bDriving)
        {
            TourBrakeTime += DeltaSeconds;
            if (TourBrakeTime >= ManualBrakeSeconds)
            {
                SuspendLocalTour();
                if (FVector::Dist(ShipLocation, TourPoint(1.0f)) <= CurrentBodyOrbitRadiusCm * 0.045f)
                {
                    TourState = EArkLocalTour::Arrived;
                    TourProgress = 1.0f;
                }
            }
        }
        return;
    }
    if (!IsLocalTourCruising()) return;
    const bool bSaturn = ActiveSolarBody == EArkSolarBody::S10_Saturn;
    const FArkDeepPath* Path = GetDeepPath();
    const float Duration = Path ? Path->Seconds : (bSaturn ? SaturnTourSeconds : MoonTourSeconds);
    TourProgress = FMath::Min(1.0f, TourProgress + DeltaSeconds / Duration);
    FVector Next = TourPoint(TourProgress);
    if (TourState == EArkLocalTour::Rejoining)
    {
        TourRejoinTime += DeltaSeconds;
        const float Alpha = FMath::SmoothStep(0.0f, 1.0f, TourRejoinTime / TourRejoinDuration);
        if (Path)
        {
            // 云内可以直线接回，避免靠近中心时沿球面绕弯或突然翻转。
            Next = FMath::Lerp(TourRejoinStart, Next, Alpha);
        }
        else
        {
            const FVector From = TourRejoinStart - CurrentBodyOrbitCenter;
            const FVector To = Next - CurrentBodyOrbitCenter;
            const FQuat Arc = FQuat::FindBetweenNormals(From.GetSafeNormal(), To.GetSafeNormal());
            const FVector Dir = FQuat::Slerp(FQuat::Identity, Arc, Alpha).RotateVector(From.GetSafeNormal());
            Next = CurrentBodyOrbitCenter + Dir * FMath::Lerp(From.Size(), To.Size(), Alpha);
        }
        if (TourRejoinTime >= TourRejoinDuration) TourState = EArkLocalTour::Cruising;
    }
    const FVector Step = Next - ShipLocation;
    const float Yaw = Step.SizeSquared2D() > 1.0
        ? FMath::FixedTurn(ShipYaw, GetHullYaw(Step), 95.0f * DeltaSeconds) : ShipYaw;
    if (!bTourLookAdjusted && CameraMode == EArkCameraMode::OrbitInspect)
    {
        const FRotator Angles = GetTourCameraAngles(Next, Yaw);
        TargetOrbitYaw += FMath::FindDeltaAngleDegrees(TargetOrbitYaw, float(Angles.Yaw));
        TargetOrbitPitch = Angles.Pitch;
    }
    SetTourShipPose(Next, Yaw);
    if (TourProgress >= 1.0f && TourState == EArkLocalTour::Cruising)
    {
        TourState = EArkLocalTour::Arrived;
        ShowToast(Path ? TEXT("已抵达 · 可环顾拍照或返回全景") :
            (bSaturn ? TEXT("环外泊位已抵达") : TEXT("月面勘察泊位已抵达")), true, 2.2f);
    }
}

bool AArkCameraPawn::IsTourDiscoveryInFrame() const
{
    if (!HasLocalTour() || CurrentSector != EArkSectorKind::SolarSystem_Cruise || ActiveSolarBody != EArkSolarBody::S10_Saturn || !ViewCamera) return false;
    if (FVector::Dist(ShipLocation, TourPoint(DiscoveryProgress)) > CurrentBodyOrbitRadiusCm * DiscoveryZoneRadii)
    {
        return false;
    }
    FMinimalViewInfo View;
    ViewCamera->GetCameraView(0.0f, View);
    if (const APlayerController* PC = Cast<APlayerController>(GetController()))
    {
        int32 Width = 0, Height = 0;
        PC->GetViewportSize(Width, Height);
        if (Width > 0 && Height > 0) View.AspectRatio = float(Width) / float(Height);
    }
    const FVector Landmark = TourRingPoint();
    const FVector RingRadius = Landmark - CurrentBodyOrbitCenter;
    // 判断明暗两道边缘都在安全取景框内，且不是远镜头中细小的一点。环带本身无碰撞体。
    FMatrix V, P, VP;
    UGameplayStatics::GetViewProjectionMatrix(View, V, P, VP);
    FVector2D Edges[2];
    for (int32 Index = 0; Index < 2; ++Index)
    {
        const FVector Edge = Landmark + RingRadius * (Index ? 0.022 : -0.022);
        const FVector Nearest = FMath::ClosestPointOnSegment(CurrentBodyOrbitCenter, View.Location, Edge);
        if (FVector::DistSquared(Nearest, CurrentBodyOrbitCenter) <= FMath::Square(double(CurrentBodyOrbitRadiusCm))) return false;
        const FVector4 Clip = VP.TransformFVector4(FVector4(Edge, 1.0));
        if (Clip.W <= 0.0) return false;
        Edges[Index] = FVector2D(Clip.X / Clip.W, Clip.Y / Clip.W);
        if (FMath::Abs(Edges[Index].X) > 0.86 || FMath::Abs(Edges[Index].Y) > 0.86) return false;
    }
    return FVector2D::Distance(Edges[0], Edges[1]) >= 0.025;
}

FString AArkCameraPawn::GetTourHint() const
{
    if (const FArkDeepPath* Path = GetDeepPath())
    {
        if (TourState == EArkLocalTour::Arrived)
            return FString::Printf(TEXT("%s · 拖动环顾，拍摄或返回全景"), Path->Name);
        if (TourState == EArkLocalTour::Manual || TourState == EArkLocalTour::Hovering)
            return TEXT("手动接管 · 松手悬停，点续飞回到航线");
        const int32 Phase = TourProgress < 0.36f ? 0 : (TourProgress < 0.73f ? 1 : 2);
        return FString::Printf(TEXT("%s · %s　%.0f%%"), Path->Name, Path->Phases[Phase], TourProgress * 100.0f);
    }
    if (ActiveSolarBody != EArkSolarBody::S10_Saturn)
    {
        return TourState == EArkLocalTour::Arrived ? TEXT("月面泊位 · 放出观察机寻找岩棱后的地球")
            : TEXT("月面掠飞 · 拖动环顾，推杆接管月舰");
    }
    if (IsTourDiscoveryInFrame()) return TEXT("卡西尼缝的明暗环带已入镜 · 可拍摄明信片");
    const FVector ToZone = TourPoint(DiscoveryProgress) - ShipLocation;
    const bool bInZone = ToZone.Size() <= CurrentBodyOrbitRadiusCm * DiscoveryZoneRadii;
    const FVector ToTarget = bInZone ? TourRingPoint() - GetActorLocation() : ToZone;
    const FRotator Aim = ToTarget.Rotation();
    const float Yaw = FMath::FindDeltaAngleDegrees(float(GetActorRotation().Yaw), float(Aim.Yaw));
    const float Pitch = float(Aim.Pitch - GetActorRotation().Pitch);
    const TCHAR* Horizontal = FMath::Abs(Yaw) < 9.0f ? TEXT("正前") : (Yaw > 0.0f ? TEXT("右侧") : TEXT("左侧"));
    const TCHAR* Vertical = Pitch > 5.0f ? TEXT("上方") : (Pitch < -5.0f ? TEXT("下方") : TEXT(""));
    if (bInZone)
    {
        return FString::Printf(TEXT("卡西尼缝观景区 · 朝%s%s看，拍下明暗环带"), Horizontal, Vertical);
    }
    return FString::Printf(TEXT("%s · 卡西尼缝观景区在%s%s %.1f km"),
        TourState == EArkLocalTour::Arrived ? TEXT("环外泊位") : TEXT("环面掠飞"),
        Horizontal, Vertical, ToZone.Size() / 100000.0);
}
