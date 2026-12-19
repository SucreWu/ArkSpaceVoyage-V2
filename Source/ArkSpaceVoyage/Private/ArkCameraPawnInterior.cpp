#include "ArkCameraPawn.h"
#include "ArkInterior.h"
#include "ArkRoomSet.h"
#include "ArkCabinAlbum.h"
#include "ArkCityStage.h"
#include "ArkHydroCell.h"
#include "ArkVoyagePlayerController.h"
#include "Camera/CameraComponent.h"
#include "Components/LightComponentBase.h"
#include "Components/SceneComponent.h"
#include "Components/SpotLightComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"

namespace
{
    using ArkRooms::EDeck;

    constexpr double EyeHeight = 1.62;
    constexpr float RideDuration = 1.45f;
    constexpr double LiftFacing = 118.;

    // 客梯在 X=-8 米，门禁板横向偏移 1.717 米。近门保持原有无方向操作，面向门时覆盖两侧门框。
    bool NearAnnexLift(const FVector& Feet, double Yaw)
    {
        const double Side = FMath::Abs(Feet.Y);
        if (Feet.X < -5.8 && Side < 1.65) return true;
        constexpr double LiftX = -8.;
        constexpr double HalfWidth = 2.15;
        if (Feet.X >= LiftX+3. || Side >= HalfWidth || FMath::Abs(Yaw) <= LiftFacing) return false;
        // 看向侧墙时不弹出回城操作。用视线在客梯墙面的横坐标判断门框范围。
        const double AimY = Feet.Y + (LiftX-Feet.X) * FMath::Tan(FMath::DegreesToRadians(Yaw));
        return FMath::Abs(AimY) < HalfWidth;
    }

    enum class EDeckAction : uint8 { None, Suit, Sky, Picture, Annex, Airlock, Lookout, Device, Detail, Return };
}

// 两个相邻舱段共用同一套交互状态。离开路线时把远端舞台连同它持有的组件全部释放。
struct FArkDeck
{
    EDeck Section = EDeck::City;
    AActor* Stage = nullptr;
    FArkRoomSet Fittings;
    TArray<FBox2D> Obstacles;
    TArray<UMaterialInstanceDynamic*> Frames;
    TUniquePtr<FArkCityStage> City;

    void SetActive(bool bActive)
    {
        Stage->SetActorHiddenInGame(!bActive);
        if (City) City->SetActive(bActive);
        if (!bActive && Fittings.Stand.Active()) Fittings.Stand.Reset();
    }

    void Release()
    {
        if (City) City->SetActive(false);
        City.Reset();
        Frames.Reset();
        Obstacles.Reset();
        Fittings = FArkRoomSet{};
        if (IsValid(Stage)) Stage->Destroy();
        Stage = nullptr;
    }
};

struct FArkCabin : FArkDeck
{
    FTransform Outside;
    FPostProcessSettings SavedOptics;
    float Fov = 90;
    bool bLamp = false;
    bool bAxisOverride = false;
    EAspectRatioAxisConstraint Axis = AspectRatio_MaintainXFOV;
    TArray<TWeakObjectPtr<ULightComponentBase>> OutsideLights;
    TSet<TWeakObjectPtr<AActor>> Masked;
    FArkDeck Adjacent;
    FArkCabinAlbum Album;
    FArkRoomLoad Rooms;
    // 支路释放时只记设备进度和启停状态，不持有网格或材质引用。
    struct FDeviceState
    {
        double Clock;
        bool bRunning;
    };
    TMap<EDeck, FDeviceState> DeviceStates;
    FVector ReturnFeet = FVector::ZeroVector;
    FRotator ReturnLook = FRotator::ZeroRotator;
    bool bGuide = false;
    bool bFromGuide = false;
    EDeck Target = EDeck::City;
    float Door = 0;
    bool bOpen = false;
    FVector Feet = ArkCityRoute::Deck(-9.,3.);
    FRotator Look = FRotator(10.,7.,0.);
    float Ride = 0;
    float Day = 1.f;
    bool bSunny = true;
    bool bChanged = false;

    void StartRide(EDeck Branch, bool bExpress = false)
    {
        // 全部支路共用客梯遮罩与两个舞台。导航往返保留出发点，步行进梯沿用原梯口。
        if (City)
        {
            ReturnFeet = Feet;
            ReturnLook = Look;
            bFromGuide = bExpress;
        }
        Target = City ? Branch : EDeck::City;
        bGuide = false;
        if (Adjacent.Stage && Adjacent.Section != Target)
        {
            if (Adjacent.Fittings.Device)
            {
                DeviceStates.Add(Adjacent.Section, FDeviceState{Adjacent.Fittings.Clock, Adjacent.Fittings.bRunning});
            }
            Adjacent.Release();
        }
        Ride = RideDuration;
        bChanged = false;
        if (Target == EDeck::City || Adjacent.Stage) return;
        Rooms.Start(Target);
    }

    void Animate()
    {
        if (City)
        {
            City->SetDay(Day);
            return;
        }
        Fittings.SetDay(Day);
        Fittings.Animate(Section, 0, Door);
    }

    void ApplyCamera(UCameraComponent& Camera) const
    {
        Camera.bOverrideAspectRatioAxisConstraint = true;
        Camera.SetAspectRatioAxisConstraint(AspectRatio_MaintainXFOV);
        Camera.SetFieldOfView(Section == EDeck::Annex ? 92.f : 88.f);
        FPostProcessSettings& PP = Camera.PostProcessSettings;
        PP = FPostProcessSettings();
        PP.bOverride_BloomIntensity = true;
        PP.bOverride_AutoExposureBias = true;
        PP.AutoExposureBias = 0.f;
        PP.BloomIntensity = City ? .15f : .18f;
        PP.bOverride_MotionBlurAmount = true;
        PP.MotionBlurAmount = 0.f;
    }

    bool Build(AActor* Viewer)
    {
        check(IsInGameThread());
        const double Start = FPlatformTime::Seconds();
        if (Stage)
        {
            SetActive(false);
            Swap(static_cast<FArkDeck&>(*this), Adjacent);
            if (IsValid(Stage))
            {
                check(Section == Target);
                SetActive(true);
                Album.Refresh(Frames);
                Animate();
                UE_LOG(LogTemp, Display, TEXT("客梯复用舱段 %s %.2f 毫秒，进程常驻 %.1f MiB"),
                    ArkRooms::Title(Section),
                    (FPlatformTime::Seconds()-Start)*1000, FPlatformMemory::GetStats().UsedPhysical/1048576.0);
                return true;
            }
        }
        Section = Target;
        FActorSpawnParameters Params;
        Params.ObjectFlags |= RF_Transient;
        Stage = Viewer->GetWorld()->SpawnActor<AActor>(AActor::StaticClass(),FTransform::Identity,Params);
        if (!Stage) return false;
        USceneComponent* Root = NewObject<USceneComponent>(Stage);
        // 静态根节点支撑共享模型与水培实例，独立运动件自行注册为可动。
        Root->SetMobility(EComponentMobility::Static);
        Stage->SetRootComponent(Root);
        Root->RegisterComponent();
        if (Section == EDeck::City)
        {
            City = MakeUnique<FArkCityStage>();
            if (!City->Build(Stage,Viewer,Frames))
            {
                Release();
                return false;
            }
            Album.Refresh(Frames);
            Animate();
            return true;
        }
        if (!Rooms.Attach(*Stage, Fittings, Obstacles)) return false;
        // 每次登舰独立保留门状态和设备进度。先复位零件，再恢复暂停，避免首帧闪回。
        const FDeviceState* Saved = DeviceStates.Find(Section);
        if (Saved) Fittings.Clock = Saved->Clock;
        Animate();
        if (Saved) Fittings.bRunning = Saved->bRunning;
        return true;
    }

    void TryStep(double X,double Y)
    {
        if (City)
        {
            const FVector Candidate(X,Y,Feet.Z);
            if (City->CanStep(Candidate)) Feet = Candidate;
            return;
        }
        if (Section == EDeck::Annex)
        {
            if (!AnnexFloor(X,Y,Door)) return;
        }
        else if (!ArkRooms::CanStep(Section, X, Y)) return;
        for (const FBox2D& B : Obstacles)
        {
            if (B.IsInside(FVector2D(X,Y))) return;
        }
        Feet = FVector(X,Y,0);
    }

    EDeckAction Action() const
    {
        if (Ride>0 || bGuide) return EDeckAction::None;
        if (Fittings.Stand.Active()) return Fittings.Stand.bInspect ? EDeckAction::Detail : EDeckAction::None;
        if (City)
        {
            if (City->Moving()) return EDeckAction::None;
            if (!City->Upper() && ArkCityRoute::IsInside(Feet)) return EDeckAction::Picture;
            switch (ArkCityRoute::Interaction(Feet, City->Upper(), Look))
            {
            case ArkCityRoute::EPort::Lobby: return EDeckAction::None;
            case ArkCityRoute::EPort::Lift: return EDeckAction::Lookout;
            case ArkCityRoute::EPort::Suit: return EDeckAction::Suit;
            case ArkCityRoute::EPort::Annex: return EDeckAction::Annex;
            default: return EDeckAction::Sky;
            }
        }
        if (Section == EDeck::Annex)
        {
            if (NearAnnexLift(Feet,Look.Yaw)) return EDeckAction::Annex;
            if (FMath::Abs(Feet.X)<2.7 && FMath::Abs(Feet.Y)<2.1) return EDeckAction::Airlock;
            return EDeckAction::None;
        }
        const bool bNearExit = Section != EDeck::Vista && Feet.X > 1.22 && FMath::Abs(Feet.Y - .954) < .94;
        const bool bAtEntry = Feet.X < -1.71 && FMath::Abs(Feet.Y) < 1. && FMath::Abs(Look.Yaw) > 116.;
        if (bNearExit || bAtEntry) return EDeckAction::Return;
        return Section == EDeck::Vista ? EDeckAction::Sky : EDeckAction::Device;
    }
};

bool AArkCameraPawn::CanBoard() const
{
    if (IsAboard() || TourState == EArkLocalTour::Entering) return false;
    return CurrentSector == EArkSectorKind::Mooring_E04
        || CurrentSector == EArkSectorKind::SolarSystem_Cruise
        || CurrentSector == EArkSectorKind::Galactic_Cruise
        || CurrentSector == EArkSectorKind::Extragalactic_Cruise;
}

void AArkCameraPawn::ToggleBoarding()
{
    if (IsAboard())
    {
        LeaveCabin();
        return;
    }
    APlayerController* PC = Cast<APlayerController>(GetController());
    if (!PC || !CanBoard()) return;
    TSharedPtr<FArkCabin> Next = MakeShared<FArkCabin>();
    Next->Album.ReadAlbum();
    if (!Next->Build(this))
    {
        ShowHudToast(TEXT("舰内资源暂不可用"),false);
        return;
    }
    if (HasLocalTour()) SuspendLocalTour();
    else
    {
        // 手动飞行时也要停在登舰位置，避免返回驾驶界面后继续惯性滑行或转向。
        ShipVelocity = FVector::ZeroVector;
        FlightVelocity = FVector::ZeroVector;
        ShipTargetYaw = ShipYaw;
    }
    MoveStick = FVector2D::ZeroVector;
    AltitudeAxis = ZoomHoldAxis = 0;
    Next->Outside = GetActorTransform();
    Next->SavedOptics = ViewCamera->PostProcessSettings;
    Next->Fov = ViewCamera->FieldOfView;
    Next->Axis = ViewCamera->AspectRatioAxisConstraint;
    Next->bAxisOverride = ViewCamera->bOverrideAspectRatioAxisConstraint;
    Next->bLamp = ProbeSpotLight->IsVisible();
    ProbeSpotLight->SetVisibility(false);
    // 只在本地视图屏蔽外景，不更改关卡对象自身的隐藏状态。
    const TSet<TObjectPtr<AActor>> AlreadyHidden(PC->HiddenActors);
    for (TActorIterator<AActor> It(GetWorld()); It; ++It)
    {
        AActor* Actor = *It;
        if (Actor==Next->Stage) continue;
        // HiddenActors 不会隔离移动前向的光照。仅记录本次关闭的灯，离舰逐盏恢复。
        TInlineComponentArray<ULightComponentBase*> Lights(Actor);
        for (ULightComponentBase* Light : Lights)
        {
            if (Light->IsVisible())
            {
                Next->OutsideLights.Add(Light);
                Light->SetVisibility(false);
            }
        }
        if (!AlreadyHidden.Contains(Actor))
        {
            PC->HiddenActors.Add(Actor);
            Next->Masked.Add(Actor);
        }
    }
    Cabin = MoveTemp(Next);
    Cabin->ApplyCamera(*ViewCamera);
    WalkCabin(0.f);
    UE_LOG(LogTemp, Display, TEXT("进舰落点 %s，脚底 %.2f %.2f %.2f"), *DeckName(),Cabin->Feet.X,Cabin->Feet.Y,Cabin->Feet.Z);
}

void AArkCameraPawn::LeaveCabin()
{
    if (!Cabin) return;
    if (APlayerController* PC = Cast<APlayerController>(GetController()))
    {
        PC->HiddenActors.RemoveAll([this](const TObjectPtr<AActor>& Actor)
        {
            return Cabin->Masked.Contains(Actor.Get());
        });
    }
    MoveStick = FVector2D::ZeroVector;
    Cabin->Rooms.Reset();
    Cabin->Adjacent.Release();
    Cabin->Release();
    for (const auto& WeakLight : Cabin->OutsideLights)
    {
        if (auto* Light = WeakLight.Get()) Light->SetVisibility(true);
    }
    SetActorTransform(Cabin->Outside);
    ViewCamera->SetFieldOfView(Cabin->Fov);
    ViewCamera->bOverrideAspectRatioAxisConstraint = Cabin->bAxisOverride;
    ViewCamera->SetAspectRatioAxisConstraint(Cabin->Axis);
    ViewCamera->PostProcessSettings = Cabin->SavedOptics;
    ProbeSpotLight->SetVisibility(Cabin->bLamp);
    Cabin.Reset();
}

void AArkCameraPawn::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    LeaveCabin();
    Super::EndPlay(EndPlayReason);
}

void AArkCameraPawn::TurnCabin(float Yaw, float Pitch)
{
    if (Cabin->bGuide || Cabin->Ride>0 || (Cabin->City && Cabin->City->Moving())) return;
    if (Cabin->Fittings.Stand.Active())
    {
        Cabin->Fittings.Stand.Drag(Yaw, Pitch);
        return;
    }
    Cabin->Look.Yaw = FRotator::NormalizeAxis(Cabin->Look.Yaw+Yaw);
    Cabin->Look.Pitch = FMath::Clamp(Cabin->Look.Pitch+Pitch,-78.0,79.0);
}

void AArkCameraPawn::WalkCabin(float DeltaSeconds)
{
    FArkCabin& C = *Cabin;
    const float Dt = FMath::Clamp(DeltaSeconds,0.f,0.08f);
    if (C.Ride>0)
    {
        C.Ride = FMath::Max(0.f,C.Ride-Dt);
        if (!C.bChanged && C.Ride <= RideDuration*0.5f)
        {
            // 到达遮罩中点后等资源就绪。若静态件超时或不完整，留在出发的城内位置。
            if (!C.Adjacent.Stage && C.Target != EDeck::City)
            {
                if (C.Rooms.Waiting())
                {
                    C.Ride = RideDuration*.5f;
                    return;
                }
                if (!C.Rooms.Ready())
                {
                    UE_LOG(LogTemp, Warning, TEXT("舱室资源尚未就绪 %s，保留悬海城"), ArkRooms::Title(C.Target));
                    C.Rooms.Reset();
                    C.Ride = 0;
                    ShowHudToast(TEXT("舱室加载未完成，请重新选择"),false);
                    return;
                }
            }
            const EDeck Previous = C.Section;
            C.bChanged = true;
            if (!C.Build(this))
            {
                if (C.Adjacent.City && IsValid(C.Adjacent.Stage))
                {
                    C.Rooms.Reset();
                    C.Release();
                    Swap(static_cast<FArkDeck&>(C), C.Adjacent);
                    C.SetActive(true);
                    C.Ride = 0;
                    ShowHudToast(TEXT("舱室暂不可用，已返回悬海城"),false);
                    return;
                }
                LeaveCabin();
                ShowHudToast(TEXT("换层失败，已回到舱外"),false);
                return;
            }
            C.ApplyCamera(*ViewCamera);
            if (C.City)
            {
                if (C.bFromGuide)
                {
                    C.Feet = C.ReturnFeet;
                    C.Look = C.ReturnLook;
                }
                else C.Feet = ArkCityRoute::Landing(Previous == EDeck::Annex, C.Look);
            }
            else
            {
                const bool bGarden = C.Section == EDeck::Annex;
                C.Feet = FVector(bGarden ? -7.28 : -2.24, 0, 0);
                C.Look = FRotator(bGarden ? -2.6 : -5.25, 0, 0);
            }
            UE_LOG(LogTemp, Display, TEXT("客梯到站 %s，脚底 %.2f %.2f %.2f，偏航 %.1f"),
                *DeckName(),C.Feet.X,C.Feet.Y,C.Feet.Z,C.Look.Yaw);
        }
    }
    else if (!C.bGuide && !C.Fittings.Stand.Active() && (!C.City || !C.City->Moving()))
    {
        const FVector Front = FRotator(0,C.Look.Yaw,0).Vector();
        const FVector Side(-Front.Y,Front.X,0);
        const double Speed = C.Fittings.Finish && C.Section != EDeck::Annex ? 2.38 : 3.65;
        const FVector Step = (Front*MoveStick.Y+Side*MoveStick.X)*(Speed*Dt);
        // 用短步分轴滑动，防止低帧时越过门框或设备边界。
        const int32 Count = FMath::CeilToInt(Step.Size()/0.065);
        for (int32 I=0; I<Count; ++I)
        {
            C.TryStep(C.Feet.X+Step.X/Count,C.Feet.Y);
            C.TryStep(C.Feet.X,C.Feet.Y+Step.Y/Count);
        }
    }
    C.Album.Tick(C.Frames);
    if (C.City) C.City->Advance(Dt,C.Feet,C.Look);
    const bool bAnnex = C.Section == EDeck::Annex;
    const bool bWasInspecting = C.Fittings.Stand.Active();
    if (bAnnex && C.Door>=0.93f && FMath::Abs(C.Feet.X)<0.8) C.bOpen = true;
    if (C.Fittings.Finish)
    {
        if (bAnnex) C.Door = FMath::FInterpConstantTo(C.Door, C.bOpen ? 1.f : 0.f, Dt, 1.45f);
        C.Fittings.Animate(C.Section, Dt, C.Door);
    }
    // 广场和观测室共用昼夜进度。过渡时换舱，目标空间继续上次的光照变化。
    const float Target = C.bSunny ? 1.f : 0.f;
    if (C.Day != Target)
    {
        C.Day = FMath::FInterpConstantTo(C.Day, Target, Dt, 0.23f);
        if (C.City) C.City->SetDay(C.Day);
        else C.Fittings.SetDay(C.Day);
    }
    if (C.Fittings.Stand.Active())
    {
        // 检视镜头在中央通道内，漫游位置和朝向始终保留，收回时原地交还控制。
        FVector2D Size = FVector2D::ZeroVector;
        if (GEngine && GEngine->GameViewport) GEngine->GameViewport->GetViewportSize(Size);
        const double Aspect = Size.X > 0 && Size.Y > 0 ? Size.X / Size.Y : 16./9.;
        const auto& Stand = C.Fittings.Stand;
        ViewCamera->SetFieldOfView(Stand.FieldOfView(Aspect));
        SetActorLocationAndRotation(FVector(-172., Stand.Home.Y, Stand.EyeZ()*100.), FRotator::ZeroRotator);
        return;
    }
    if (bWasInspecting) C.ApplyCamera(*ViewCamera);
    SetActorLocationAndRotation((C.Feet+FVector(0,0,EyeHeight))*100.0,C.Look);
    if (bAnnex && C.Ride<=0) ArkHydro::Sample(C.Feet,C.Look,C.Fittings.Finish!=nullptr);
}

FString AArkCameraPawn::CabinGuideLabel() const
{
    if (!Cabin || Cabin->Ride > 0 || (Cabin->City && Cabin->City->Moving())) return {};
    return Cabin->City ? TEXT("舱室导航") : TEXT("返回悬海城");
}

bool AArkCameraPawn::CabinGuideOpen() const
{
    return Cabin && Cabin->bGuide;
}

void AArkCameraPawn::ToggleCabinGuide()
{
    if (!Cabin || Cabin->Ride > 0) return;
    if (!Cabin->City)
    {
        VisitCabin(EDeck::City);
        return;
    }
    if (Cabin->City->Moving()) return;
    if (auto* PC = Cast<AArkVoyagePlayerController>(GetController())) PC->ClearDrivingInput();
    Cabin->bGuide = !Cabin->bGuide;
}

bool AArkCameraPawn::VisitCabin(EArkCabinStop Stop)
{
    if (!Cabin || Cabin->Ride > 0 || (Stop != EDeck::City && !ArkRooms::Fitted(Stop))) return false;
    if (Cabin->City)
    {
        if (Stop == EDeck::City || Cabin->City->Moving()) return false;
    }
    else if (Stop != EDeck::City) return false;
    if (auto* PC = Cast<AArkVoyagePlayerController>(GetController())) PC->ClearDrivingInput();
    Cabin->StartRide(Stop, true);
    return true;
}

bool AArkCameraPawn::CanInspectSuit() const
{
    return Cabin && Cabin->Ride <= 0 && Cabin->Section == EDeck::Suit && Cabin->Fittings.Stand.Body;
}

bool AArkCameraPawn::InspectingSuit() const
{
    return CanInspectSuit() && Cabin->Fittings.Stand.Active();
}

void AArkCameraPawn::ToggleSuitView()
{
    if (!CanInspectSuit()) return;
    if (auto* PC = Cast<AArkVoyagePlayerController>(GetController())) PC->ClearDrivingInput();
    FArkSuitStand& Stand = Cabin->Fittings.Stand;
    if (Stand.Active() && !Stand.bInspect) return;
    Stand.bInspect = !Stand.bInspect;
    Stand.bDetail = false;
    Stand.Aim = Stand.bInspect ? -24. : 0.;
}

void AArkCameraPawn::AimSuit(float Degrees)
{
    if (InspectingSuit() && Cabin->Fittings.Stand.bInspect && FMath::IsFinite(Degrees))
    {
        Cabin->Fittings.Stand.Aim = FRotator::NormalizeAxis(Degrees);
    }
}

void AArkCameraPawn::UseCabin()
{
    if (!Cabin) return;
    FArkCabin& C = *Cabin;
    const EDeckAction Action = C.Action();
    switch (Action)
    {
    case EDeckAction::Return:
        VisitCabin(EDeck::City);
        break;
    case EDeckAction::Device:
        C.Fittings.Toggle();
        break;
    case EDeckAction::Detail:
        C.Fittings.Stand.bDetail = !C.Fittings.Stand.bDetail;
        break;
    case EDeckAction::Lookout:
        if (auto* PC = Cast<AArkVoyagePlayerController>(GetController())) PC->ClearDrivingInput();
        C.City->StartLift(C.Feet,C.Look);
        break;
    case EDeckAction::Suit:
    case EDeckAction::Annex:
        if (AArkVoyagePlayerController* PC = Cast<AArkVoyagePlayerController>(GetController())) PC->ClearDrivingInput();
        C.StartRide(Action==EDeckAction::Annex ? EDeck::Annex : EDeck::Suit);
        break;
    case EDeckAction::Airlock:
        if (!C.bOpen || FMath::Abs(C.Feet.X)>=0.8) C.bOpen = !C.bOpen;
        break;
    case EDeckAction::Sky:
        C.bSunny = !C.bSunny;
        UE_LOG(LogTemp,Display,TEXT("%s开始切换至%s"),ArkRooms::Title(C.Section),C.bSunny ? TEXT("清晨") : TEXT("星夜"));
        break;
    case EDeckAction::Picture:
        C.Album.Next();
        C.Album.Refresh(C.Frames);
        break;
    default: break;
    }
}

float AArkCameraPawn::LiftFade() const
{
    if (!Cabin) return 0;
    return FMath::SmoothStep(0.f,0.48f,FMath::Min(Cabin->Ride,RideDuration-Cabin->Ride));
}

FString AArkCameraPawn::RoutePhase() const
{
    if (Cabin)
    {
        if (Cabin->Ride>0) return TEXT("客梯");
        if (Cabin->City && Cabin->City->Moving()) return TEXT("D07观景梯");
        return DeckName().Replace(TEXT(" "), TEXT(""));
    }
    const TCHAR* Mode = HasLocalTour() ? TEXT("巡航") : TEXT("观测");
    switch (CurrentSector)
    {
    case EArkSectorKind::SolarSystem_Cruise:
        return FString::Printf(TEXT("S%02d%s"), (int32(ActiveSolarBody)+1)%17, Mode);
    case EArkSectorKind::Galactic_Cruise:
        return FString::Printf(TEXT("G%02d%s"), int32(ActiveGalacticBody)+1, Mode);
    case EArkSectorKind::Extragalactic_Cruise:
        return FString::Printf(TEXT("X%02d%s"), ActiveExtragalacticBody == EArkExtragalacticBody::X09_SMACS0723
            ? 9 : int32(ActiveExtragalacticBody)+1, Mode);
    default:
        return GetWorld()->GetMapName();
    }
}

FString AArkCameraPawn::DeckName() const
{
    if (!Cabin) return {};
    const FVector& P = Cabin->Feet;
    if (Cabin->City)
    {
        if (Cabin->City->Moving()) return TEXT("D07   观景梯");
        if (Cabin->City->Upper()) return TEXT("D07   高台观景层");
        return ArkCityRoute::IsInside(P) ? TEXT("D07   个人舱") : TEXT("D07   悬海城");
    }
    if (Cabin->Section == EDeck::Annex) return P.X > 0 ? TEXT("D08   独立生态室") : TEXT("D08   战术值班室");
    return ArkRooms::Title(Cabin->Section);
}

FString AArkCameraPawn::CabinAction() const
{
    if (!Cabin) return {};
    switch (Cabin->Action())
    {
    case EDeckAction::Return: return TEXT("穿门回城");
    case EDeckAction::Detail: return Cabin->Fittings.Stand.bDetail ? TEXT("查看全身") : TEXT("放大细节");
    case EDeckAction::Device:
        if (Cabin->Section == EDeck::Gym) return Cabin->Fittings.bRunning ? TEXT("暂停跑台") : TEXT("启动跑台");
        if (Cabin->Section == EDeck::Command) return Cabin->Fittings.bRunning ? TEXT("暂停推演") : TEXT("继续推演");
        return Cabin->Fittings.bRunning ? TEXT("暂停扫描") : TEXT("恢复扫描");
    case EDeckAction::Lookout: return Cabin->City->Upper() ? TEXT("下至街面") : TEXT("升至高台");
    case EDeckAction::Suit: return TEXT("前往机甲实验室");
    case EDeckAction::Annex: return Cabin->City ? TEXT("前往生态区") : TEXT("返回悬海城");
    case EDeckAction::Airlock:
        if (Cabin->bOpen && FMath::Abs(Cabin->Feet.X)<0.8) return {};
        return Cabin->bOpen ? TEXT("关闭隔离门") : TEXT("开启隔离门");
    case EDeckAction::Sky: return Cabin->bSunny ? TEXT("切换星夜") : TEXT("启动日出");
    case EDeckAction::Picture: return TEXT("更换照片");
    default: return {};
    }
}

FString AArkCameraPawn::CabinTip() const
{
    if (!Cabin) return {};
    if (Cabin->Ride>0) return TEXT("甲板换乘中");
    if (Cabin->bGuide) return TEXT("选择要前往的舱室");
    if (InspectingSuit())
    {
        if (!Cabin->Fittings.Stand.bInspect) return TEXT("检修托台归位中");
        return Cabin->Fittings.Stand.bDetail ? TEXT("左右旋转 · 上下看细节") : TEXT("潮卫 · 左右拖动旋转");
    }
    if (Cabin->City) return Cabin->City->Tip(Cabin->Feet, Cabin->Look);
    if (Cabin->Action() == EDeckAction::Return) return TEXT("前方舱门通往悬海城");
    switch (Cabin->Section)
    {
    case EDeck::Suit: return TEXT("重型动力甲 · 右侧查看装配图");
    case EDeck::Med: return TEXT("单床扫描位 · 右侧查看监护屏");
    case EDeck::Gym: return TEXT("临窗跑台 · 右侧力量训练区");
    case EDeck::Command: return TEXT("战术沙盘 · 右侧双人指挥席");
    case EDeck::Vista: return TEXT("观测台可切换昼夜 · 与广场同步");
    default: break;
    }
    if (Cabin->Section == EDeck::Annex)
    {
        const double Facing = FMath::Abs(Cabin->Look.Yaw);
        if (Cabin->Action()==EDeckAction::Annex)
        {
            if (Facing > LiftFacing) return TEXT("前方客梯回悬海城");
            return TEXT("穿过隔离门去生态室 · 客梯回城");
        }
        if (Cabin->bOpen && FMath::Abs(Cabin->Feet.X)<.8) return TEXT("隔离门自动保持开启");
        if (Cabin->Feet.X>0)
        {
            if (!Cabin->bOpen) return TEXT("靠近隔离门可开门返回值班室");
            return TEXT("沿绿色光带原路返回值班室");
        }
        if (Facing > LiftFacing) return TEXT("沿琥珀色光带返回客梯");
        return Cabin->bOpen ? TEXT("隔离门已开启 · 通往生态室") : TEXT("靠近隔离门开启通往生态室的通道");
    }
    return {};
}
