#include "ArkVoyagePlayerController.h"

#include "ArkCameraPawn.h"
#include "ArkSurveySubsystem.h"
#include "SArkVoyageHUDWidget.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "InputKeyEventArgs.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/CoreDelegates.h"
#include "Misc/PackageName.h"
#include "Widgets/SWeakWidget.h"
#include "DynamicRHI.h"
#include "RenderTimer.h"
#include "Misc/CommandLine.h"

// 仅在显式采样时按段批量输出。固定步长预览用真实墙钟间隔，GPU 不支持计时则记零。
struct FArkRouteStats
{
    double Previous = 0;
    double Start = 0;
    bool bAboard = false;
    FString Phase;
    FString Samples;

    void Flush()
    {
        if (Samples.IsEmpty()) return;
        UE_LOG(LogTemp, Display, TEXT("漫游采样 场景=%s 常驻=%.1f 帧=%s"), *Phase,
            FPlatformMemory::GetStats().UsedPhysical/1048576.0, *Samples);
        Samples.Reset();
    }

    void Record(const AArkCameraPawn& View)
    {
        const double Now = FPlatformTime::Seconds();
        if (Previous > 0)
        {
            const FString Scene = bAboard != View.IsAboard() ?
                FString(bAboard ? TEXT("离舰") : TEXT("进舰")) : View.RoutePhase();
            if (Scene != Phase || Now-Start>=1 || Samples.Len()>780)
            {
                Flush();
                Start = Now;
                Phase = Scene;
            }
            if (!Samples.IsEmpty()) Samples.AppendChar(',');
            Samples.Appendf(TEXT("%.2f/%.2f/%.2f/%.2f"), (Now-Previous)*1000,
                FPlatformTime::ToMilliseconds(GGameThreadTime), FPlatformTime::ToMilliseconds(GRenderThreadTime),
                FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
        }
        bAboard = View.IsAboard();
        Previous = Now;
    }
};

AArkVoyagePlayerController::AArkVoyagePlayerController()
{
    bShowMouseCursor = false;
    bEnableClickEvents = false;
    bEnableTouchEvents = true;
}

void AArkVoyagePlayerController::BeginPlay()
{
    Super::BeginPlay();

    // 彻底关闭引擎默认的灰圈虚拟摇杆（原无响应摇杆），交由自定义 Slate 触控 HUD 与原生多指手势接管。
    ActivateTouchInterface(nullptr);

    // 隐藏 Development 包左上角的引擎内部调试提示条，保持手机端影院级纯净画面。
    if (GEngine)
    {
        GEngine->bEnableOnScreenDebugMessages = false;
    }

    FInputModeGameAndUI InputMode;
    InputMode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    InputMode.SetHideCursorDuringCapture(false);
    SetInputMode(InputMode);

#if PLATFORM_DESKTOP
    bShowMouseCursor = true;
#else
    bShowMouseCursor = false;
#endif

    MountMobileHUD();
    if (IsLocalController())
    {
#if !UE_BUILD_SHIPPING
        if (FParse::Param(FCommandLine::Get(), TEXT("ArkRouteStats"))) RouteStats = MakeShared<FArkRouteStats>();
#endif
        FCoreDelegates::ApplicationWillDeactivateDelegate.AddUObject(this, &AArkVoyagePlayerController::SuspendForInterruption);
        FCoreDelegates::ApplicationWillEnterBackgroundDelegate.AddUObject(this, &AArkVoyagePlayerController::SuspendForInterruption);
    }
}

void AArkVoyagePlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    FCoreDelegates::ApplicationWillDeactivateDelegate.RemoveAll(this);
    FCoreDelegates::ApplicationWillEnterBackgroundDelegate.RemoveAll(this);
    if (RouteStats) RouteStats->Flush();
    UnmountMobileHUD();
    Super::EndPlay(EndPlayReason);
}

void AArkVoyagePlayerController::MountMobileHUD()
{
    if (!IsLocalController() || !FApp::CanEverRender() || IsRunningCommandlet())
    {
        return;
    }
    if (!GEngine || !GEngine->GameViewport)
    {
        return;
    }
    if (MobileHUDWidget.IsValid())
    {
        return;
    }

    MobileHUDWidget = SNew(SArkVoyageHUDWidget).Controller(this);
    ViewportWidgetWrapper = SNew(SWeakWidget).PossiblyNullContent(MobileHUDWidget.ToSharedRef());
    GEngine->GameViewport->AddViewportWidgetContent(ViewportWidgetWrapper.ToSharedRef(), 20);
}

void AArkVoyagePlayerController::UnmountMobileHUD()
{
    if (ViewportWidgetWrapper.IsValid() && GEngine && GEngine->GameViewport)
    {
        GEngine->GameViewport->RemoveViewportWidgetContent(ViewportWidgetWrapper.ToSharedRef());
    }
    ViewportWidgetWrapper.Reset();
    MobileHUDWidget.Reset();
}

AArkCameraPawn* AArkVoyagePlayerController::GetArkPawn() const
{
    return Cast<AArkCameraPawn>(GetPawn());
}

bool AArkVoyagePlayerController::IsCurrentMap(const FString& MapPath) const
{
    return GetWorld() && UGameplayStatics::GetCurrentLevelName(this, true).Equals(FPackageName::GetShortName(MapPath));
}

TOptional<EArkSolarBody> AArkVoyagePlayerController::GetGuidedDestination() const
{
    const AArkCameraPawn* CameraPawn = GetArkPawn();
    if (!CameraPawn) return {};
    const EArkSectorKind Sector = CameraPawn->GetTelemetry().Sector;
    if (Sector == EArkSectorKind::LunarRidge_E06 && CameraPawn->GetTelemetry().bMissionCompleted)
    {
        return EArkSolarBody::S10_Saturn;
    }
    if (Sector == EArkSectorKind::Mooring_E04)
    {
        const UGameInstance* GI = GetGameInstance();
        const UArkSurveySubsystem* Survey = GI ? GI->GetSubsystem<UArkSurveySubsystem>() : nullptr;
        return Survey && Survey->IsSectorCompleted(EArkSectorKind::LunarRidge_E06)
            ? EArkSolarBody::S10_Saturn : EArkSolarBody::S05_Moon;
    }
    return {};
}

FString AArkVoyagePlayerController::GetVoyageActionLabel() const
{
    if (const AArkCameraPawn* CameraPawn = GetArkPawn())
    {
        if (CameraPawn->HasLocalTour()) return CameraPawn->GetTourActionLabel();
        if (CameraPawn->HasRegionView()) return CameraPawn->GetRegionActionLabel();
        if (CameraPawn->HasDeepPath()) return CameraPawn->GetDeepActionLabel();
    }
    const TOptional<EArkSolarBody> Target = GetGuidedDestination();
    if (!Target.IsSet()) return {};
    return Target.GetValue() == EArkSolarBody::S05_Moon ? TEXT("去月球拍地球") : TEXT("去土星看环");
}

void AArkVoyagePlayerController::ActivateVoyageAction()
{
    if (const auto* View = GetArkPawn(); View && View->IsAboard()) return;
    if (MobileHUDWidget.IsValid() && (MobileHUDWidget->HasOpenPanel() || MobileHUDWidget->IsFullscreenMode())) return;
    if (AArkCameraPawn* PawnView = GetArkPawn(); PawnView && PawnView->HasRegionView())
    {
        PawnView->ToggleRegionView();
        return;
    }
    if (AArkCameraPawn* CameraPawn = GetArkPawn(); CameraPawn && (CameraPawn->HasLocalTour() || CameraPawn->HasDeepPath()))
    {
        if (CameraPawn->HasLocalTour()) CameraPawn->ActivateTourAction();
        else CameraPawn->BeginDeepTour();
        return;
    }
    const TOptional<EArkSolarBody> Target = GetGuidedDestination();
    if (Target.IsSet()) WarpToSolarBody(Target.GetValue());
}

void AArkVoyagePlayerController::ToggleBoarding()
{
    AArkCameraPawn* View = GetArkPawn();
    if (!View || (!View->IsAboard() && !View->CanBoard())) return;
    if (MobileHUDWidget.IsValid() && MobileHUDWidget->HasOpenPanel()) return;
    SetFullscreenMode(false);
    InterruptPhoto();
    ClearDrivingInput();
    View->ToggleBoarding();
}

void AArkVoyagePlayerController::InterruptPhoto()
{
    if (UGameInstance* GI = GetGameInstance())
    {
        if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
        {
            Survey->InterruptPhoto();
        }
    }
}

void AArkVoyagePlayerController::ClearDrivingInput()
{
    ++DrivingInputGeneration;
    ActiveViewportTouches.Empty();
    PreviousPinchDistance = 0.0f;
    bWasTwoFingerPinch = false;
    bDesktopDragging = false;
    LastQuickTapTimeSec = LastDesktopClickTimeSec = -10.0;
    if (AArkCameraPawn* CameraPawn = GetArkPawn())
    {
        CameraPawn->SetMoveStickInput(FVector2D::ZeroVector);
        CameraPawn->SetAltitudeInput(0.0f);
        CameraPawn->SetContinuousZoomInput(0.0f);
    }
}

void AArkVoyagePlayerController::SuspendForInterruption()
{
    InterruptPhoto();
    if (MobileHUDWidget.IsValid()) MobileHUDWidget->CancelPanelResume();
    ClearDrivingInput();
    if (AArkCameraPawn* CameraPawn = GetArkPawn(); CameraPawn && !CameraPawn->IsAboard()) CameraPawn->SuspendLocalTour();
}

void AArkVoyagePlayerController::FlushPressedKeys()
{
    Super::FlushPressedKeys();
    SuspendForInterruption();
}

bool AArkVoyagePlayerController::InputKey(const FInputKeyEventArgs& Params)
{
    if (Params.Key == EKeys::Android_Back && MobileHUDWidget.IsValid())
    {
        if (Params.Event == IE_Pressed)
        {
            AArkCameraPawn* View = GetArkPawn();
            const bool bAboard = View && View->IsAboard();
            bBackKeyHandled = MobileHUDWidget->IsFullscreenMode() || MobileHUDWidget->HasOpenPanel() || bAboard;
            if (MobileHUDWidget->IsFullscreenMode()) MobileHUDWidget->SetFullscreenMode(false);
            else if (MobileHUDWidget->HasOpenPanel()) MobileHUDWidget->ClosePanel(true);
            else if (bAboard && View->CabinGuideOpen()) View->ToggleCabinGuide();
            else if (bAboard && View->InspectingSuit()) View->ToggleSuitView();
            else if (bAboard) ToggleBoarding();
        }
        if (bBackKeyHandled)
        {
            if (Params.Event == IE_Released) bBackKeyHandled = false;
            return true;
        }
    }
    return Super::InputKey(Params);
}

void AArkVoyagePlayerController::PrepareForTravel()
{
    InterruptPhoto();
    // OpenLevel 在下一帧执行。同帧点回本图时，仅撤销本控制器刚发出的旧跃迁。
    if (!PendingSectorPath.IsEmpty())
    {
        FWorldContext* Context = GEngine ? GEngine->GetWorldContextFromWorld(GetWorld()) : nullptr;
        if (Context && Context->TravelURL.Equals(PendingSectorPath, ESearchCase::IgnoreCase))
        {
            Context->TravelURL.Reset();
            if (UGameInstance* GI = GetGameInstance())
            {
                if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                {
                    FArkPhotoReplayRecord CancelledReplay;
                    Survey->ConsumePendingReplay(CancelledReplay);
                }
            }
        }
        PendingSectorPath.Reset();
    }
    if (MobileHUDWidget.IsValid()) MobileHUDWidget->ClosePanel(false);
    ClearDrivingInput();
}

void AArkVoyagePlayerController::SwitchToSector(EArkSectorKind TargetSector)
{
    PrepareForTravel();
    PendingSectorPath = UArkSurveySubsystem::GetMapPathForSector(TargetSector);
    UGameplayStatics::OpenLevel(this, FName(*PendingSectorPath));
}

void AArkVoyagePlayerController::WarpToSolarBody(EArkSolarBody TargetBody)
{
    if (UGameInstance* GI = GetGameInstance())
    {
        if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
        {
            Survey->SetPendingSolarBody(TargetBody);
        }
    }

    if (IsCurrentMap(UArkSurveySubsystem::GetMapPathForSector(EArkSectorKind::SolarSystem_Cruise)))
    {
        if (AArkCameraPawn* ArkPawn = GetArkPawn())
        {
            PrepareForTravel();
            ArkPawn->WarpToSolarBody(TargetBody);
            return;
        }
    }
    SwitchToSector(EArkSectorKind::SolarSystem_Cruise);
}

void AArkVoyagePlayerController::StepSolarBody(int32 Delta)
{
    if (AArkCameraPawn* ArkPawn = GetArkPawn())
    {
        PrepareForTravel();
        ArkPawn->StepSolarBody(Delta);
    }
}

void AArkVoyagePlayerController::WarpToGalacticBody(EArkGalacticBody TargetBody)
{
    if (UGameInstance* GI = GetGameInstance())
    {
        if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
        {
            Survey->SetPendingGalacticBody(TargetBody);
        }
    }

    if (IsCurrentMap(UArkSurveySubsystem::GetMapPathForSector(EArkSectorKind::Galactic_Cruise)))
    {
        if (AArkCameraPawn* ArkPawn = GetArkPawn())
        {
            PrepareForTravel();
            ArkPawn->WarpToGalacticBody(TargetBody);
            return;
        }
    }
    SwitchToSector(EArkSectorKind::Galactic_Cruise);
}

void AArkVoyagePlayerController::StepGalacticBody(int32 Delta)
{
    if (AArkCameraPawn* ArkPawn = GetArkPawn())
    {
        PrepareForTravel();
        ArkPawn->StepGalacticBody(Delta);
    }
}

void AArkVoyagePlayerController::WarpToExtragalacticBody(EArkExtragalacticBody TargetBody)
{
    if (UGameInstance* GI = GetGameInstance())
    {
        if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
        {
            Survey->SetPendingExtragalacticBody(TargetBody);
        }
    }

    if (IsCurrentMap(UArkSurveySubsystem::GetMapPathForSector(EArkSectorKind::Extragalactic_Cruise)))
    {
        if (AArkCameraPawn* ArkPawn = GetArkPawn())
        {
            PrepareForTravel();
            ArkPawn->WarpToExtragalacticBody(TargetBody);
            return;
        }
    }
    SwitchToSector(EArkSectorKind::Extragalactic_Cruise);
}

void AArkVoyagePlayerController::StepExtragalacticBody(int32 Delta)
{
    if (AArkCameraPawn* ArkPawn = GetArkPawn())
    {
        PrepareForTravel();
        ArkPawn->StepExtragalacticBody(Delta);
    }
}

void AArkVoyagePlayerController::SetStarMapOpen(bool bOpen)
{
    if (MobileHUDWidget.IsValid())
    {
        MobileHUDWidget->SetStarMapDrawerOpen(bOpen);
    }
}

void AArkVoyagePlayerController::SetStarMapTab(int32 TabIndex)
{
    if (MobileHUDWidget.IsValid())
    {
        MobileHUDWidget->SetStarMapTab(TabIndex);
    }
}

void AArkVoyagePlayerController::SetFullscreenMode(bool bFullscreen)
{
    if (MobileHUDWidget.IsValid())
    {
        MobileHUDWidget->SetFullscreenMode(bFullscreen);
    }
}

void AArkVoyagePlayerController::SetHudCollapsed(bool bCollapseRibbon, bool bCollapseControls)
{
    if (MobileHUDWidget.IsValid())
    {
        MobileHUDWidget->SetHudCollapsed(bCollapseRibbon, bCollapseControls);
    }
}

void AArkVoyagePlayerController::ReplayArchivePhoto(int32 ArchiveIndex)
{
    UGameInstance* GI = GetGameInstance();
    if (!GI)
    {
        return;
    }
    UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>();
    if (!Survey)
    {
        return;
    }
    const TArray<FArkPhotoReplayRecord>& Archive = Survey->GetArchive();
    if (!Archive.IsValidIndex(ArchiveIndex))
    {
        return;
    }
    const FArkPhotoReplayRecord TargetRecord = Archive[ArchiveIndex];
    PrepareForTravel();
    if (IsCurrentMap(TargetRecord.SectorMapPath))
    {
        if (AArkCameraPawn* ArkPawn = GetArkPawn())
        {
            ArkPawn->ApplyReplayRecord(TargetRecord);
        }
    }
    else
    {
        Survey->QueueReplayRecord(ArchiveIndex);
        PendingSectorPath = TargetRecord.SectorMapPath;
        UGameplayStatics::OpenLevel(this, FName(*PendingSectorPath));
    }
}

void AArkVoyagePlayerController::PlayerTick(float DeltaTime)
{
    Super::PlayerTick(DeltaTime);
    if (const auto* View = GetArkPawn(); RouteStats && View) RouteStats->Record(*View);

    if (DeltaTime > 0.0001f)
    {
        const float InstantFps = FMath::Clamp(1.0f / DeltaTime, 1.0f, 240.0f);
        SmoothedFps = FMath::Lerp(SmoothedFps, InstantFps, 0.12f);
    }

#if PLATFORM_DESKTOP
    HandleDesktopFallbackInput();
#endif
}

void AArkVoyagePlayerController::HandleDesktopFallbackInput()
{
    AArkCameraPawn* ArkPawn = GetArkPawn();
    if (!ArkPawn)
    {
        return;
    }
    if (MobileHUDWidget.IsValid() && MobileHUDWidget->HasOpenPanel()) return;

    if (ArkPawn->InspectingSuit() && WasInputKeyJustPressed(EKeys::Escape))
    {
        ArkPawn->ToggleSuitView();
        return;
    }
    if (ArkPawn->CabinGuideOpen())
    {
        if (WasInputKeyJustPressed(EKeys::Escape) || WasInputKeyJustPressed(EKeys::M)) ArkPawn->ToggleCabinGuide();
        return;
    }
    if (ArkPawn->IsAboard() && WasInputKeyJustPressed(EKeys::M) && (!MobileHUDWidget.IsValid() || !MobileHUDWidget->IsFullscreenMode()))
    {
        ArkPawn->ToggleCabinGuide();
        return;
    }
    if (WasInputKeyJustPressed(EKeys::B))
    {
        ToggleBoarding();
        return;
    }

    // 舱内共用鼠标拖转与移动，屏蔽舱外镜头和摄影快捷键。
    const bool bAboard = ArkPawn->IsAboard();
    float MouseX = 0.0f, MouseY = 0.0f;
    if (GetMousePosition(MouseX, MouseY))
    {
        const FVector2D CurPos(MouseX, MouseY);
        if (IsInputKeyDown(EKeys::LeftMouseButton))
        {
            if (bDesktopDragging)
            {
                const FVector2D Delta = CurPos - LastMousePos;
                ArkPawn->AddOrbitOrLookInput(Delta.X * 0.28f, -Delta.Y * 0.24f);
            }
            bDesktopDragging = true;
        }
        else
        {
            bDesktopDragging = false;
        }
        LastMousePos = CurPos;
    }

    if (!bAboard && WasInputKeyJustPressed(EKeys::MouseScrollUp))
    {
        ArkPawn->AdjustZoomStep(1.0f);
    }
    else if (!bAboard && WasInputKeyJustPressed(EKeys::MouseScrollDown))
    {
        ArkPawn->AdjustZoomStep(-1.0f);
    }

    const bool bMoveKey = IsInputKeyDown(EKeys::W) || IsInputKeyDown(EKeys::S) || IsInputKeyDown(EKeys::A) || IsInputKeyDown(EKeys::D);
    if (bMoveKey)
    {
        FVector2D Stick = FVector2D::ZeroVector;
        if (IsInputKeyDown(EKeys::W)) Stick.Y += 1.0f;
        if (IsInputKeyDown(EKeys::S)) Stick.Y -= 1.0f;
        if (IsInputKeyDown(EKeys::D)) Stick.X += 1.0f;
        if (IsInputKeyDown(EKeys::A)) Stick.X -= 1.0f;
        ArkPawn->SetMoveStickInput(Stick);
    }
    else if (WasInputKeyJustReleased(EKeys::W) || WasInputKeyJustReleased(EKeys::S) || WasInputKeyJustReleased(EKeys::A) || WasInputKeyJustReleased(EKeys::D))
    {
        ArkPawn->SetMoveStickInput(FVector2D::ZeroVector);
    }

    if (bAboard)
    {
        if (WasInputKeyJustPressed(EKeys::E) && !ArkPawn->CabinAction().IsEmpty()) ArkPawn->UseCabin();
    }
    else if (IsInputKeyDown(EKeys::E))
    {
        ArkPawn->SetAltitudeInput(1.0f);
    }
    else if (IsInputKeyDown(EKeys::Q))
    {
        ArkPawn->SetAltitudeInput(-1.0f);
    }
    else if (WasInputKeyJustReleased(EKeys::E) || WasInputKeyJustReleased(EKeys::Q))
    {
        ArkPawn->SetAltitudeInput(0.0f);
    }

    if (!bAboard && WasInputKeyJustPressed(EKeys::SpaceBar))
    {
        ArkPawn->CaptureShutterPhoto();
    }

    // 桌面快捷键：Esc / H 切换全屏沉浸模式，R 一键还原初始视角，鼠标双击退出全屏
    if (WasInputKeyJustPressed(EKeys::Escape) || WasInputKeyJustPressed(EKeys::H))
    {
        if (MobileHUDWidget.IsValid())
        {
            MobileHUDWidget->SetFullscreenMode(!MobileHUDWidget->IsFullscreenMode());
        }
    }
    if (!bAboard && WasInputKeyJustPressed(EKeys::R))
    {
        ArkPawn->ResetActiveViewToInitial();
    }
    if (WasInputKeyJustPressed(EKeys::LeftMouseButton) && MobileHUDWidget.IsValid() && MobileHUDWidget->IsFullscreenMode())
    {
        const double Now = FPlatformTime::Seconds();
        const FVector2D CurPos(MouseX, MouseY);
        if ((Now - LastDesktopClickTimeSec) < 0.38 && FVector2D::Distance(CurPos, LastDesktopClickPos) < 48.0f)
        {
            MobileHUDWidget->SetFullscreenMode(false);
            LastDesktopClickTimeSec = -10.0;
        }
        else
        {
            LastDesktopClickTimeSec = Now;
            LastDesktopClickPos = CurPos;
        }
    }
}

bool AArkVoyagePlayerController::InputTouch(
    const FTouchId TouchId,
    const ETouchType::Type Type,
    const FVector2D& TouchLocation,
    const float Force,
    const uint64 Timestamp)
{
    AArkCameraPawn* ArkPawn = GetArkPawn();
    if (!ArkPawn)
    {
        return Super::InputTouch(TouchId, Type, TouchLocation, Force, Timestamp);
    }
    if (MobileHUDWidget.IsValid() && MobileHUDWidget->HasOpenPanel()) return true;

    int32 ViewW = 1920, ViewH = 1080;
    GetViewportSize(ViewW, ViewH);
    const float InvW = 1.0f / FMath::Max(320.0f, static_cast<float>(ViewW));
    const float InvH = 1.0f / FMath::Max(240.0f, static_cast<float>(ViewH));

    if (Type == ETouchType::Began)
    {
        ActiveViewportTouches.Add(TouchId, TouchLocation);
        if (ActiveViewportTouches.Num() == 1)
        {
            SingleTouchStartPos = TouchLocation;
            SingleTouchTotalMove = 0.0f;
        }
        if (ActiveViewportTouches.Num() >= 2)
        {
            TArray<FVector2D> Pts;
            ActiveViewportTouches.GenerateValueArray(Pts);
            PreviousPinchDistance = FVector2D::Distance(Pts[0], Pts[1]);
            bWasTwoFingerPinch = true;
        }
        else
        {
            bWasTwoFingerPinch = false;
        }
    }
    else if (Type == ETouchType::Moved)
    {
        if (FVector2D* Prev = ActiveViewportTouches.Find(TouchId))
        {
            const FVector2D Delta = TouchLocation - *Prev;
            *Prev = TouchLocation;
            SingleTouchTotalMove += Delta.Size();

            if (ActiveViewportTouches.Num() == 1 && !bWasTwoFingerPinch)
            {
                // 单指丝滑 360° 环绕 / 观察转向（按屏宽归一化，不同分辨率手机手感一致）
                const float YawDeg = Delta.X * InvW * 240.0f;
                const float PitchDeg = -Delta.Y * InvH * 155.0f;
                ArkPawn->AddOrbitOrLookInput(YawDeg, PitchDeg);
            }
            else if (ActiveViewportTouches.Num() >= 2)
            {
                TArray<FVector2D> Pts;
                ActiveViewportTouches.GenerateValueArray(Pts);
                const float NewDist = FVector2D::Distance(Pts[0], Pts[1]);
                if (!ArkPawn->IsAboard() && PreviousPinchDistance > 16.0f && NewDist > 16.0f)
                {
                    const float Ratio = FMath::Clamp(NewDist / PreviousPinchDistance, 0.75f, 1.35f);
                    ArkPawn->ApplyPinchZoomFactor(Ratio);
                }
                PreviousPinchDistance = NewDist;
                bWasTwoFingerPinch = true;
            }
        }
    }
    else if (Type == ETouchType::Ended)
    {
        // 中断后旧手指的抬起事件不属于下一轮操作。
        if (!ActiveViewportTouches.Contains(TouchId)) return true;
        const bool bQuickTap = (ActiveViewportTouches.Num() == 1 && !bWasTwoFingerPinch && SingleTouchTotalMove < 22.0f);
        ActiveViewportTouches.Remove(TouchId);
        if (bQuickTap)
        {
            const double Now = FPlatformTime::Seconds();
            const bool bDoubleTap = ((Now - LastQuickTapTimeSec) < 0.38)
                && (FVector2D::Distance(TouchLocation, LastQuickTapPos) < 88.0f);
            if (bDoubleTap && MobileHUDWidget.IsValid() && MobileHUDWidget->IsFullscreenMode())
            {
                MobileHUDWidget->SetFullscreenMode(false);
                LastQuickTapTimeSec = -10.0;
            }
            else
            {
                LastQuickTapTimeSec = Now;
                LastQuickTapPos = TouchLocation;
                if (!ArkPawn->IsAboard() && ArkPawn->GetTelemetry().Sector == EArkSectorKind::Lensing_X09)
                {
                    ArkPawn->TrySelectX09ArcAtScreenPos(TouchLocation);
                }
            }
        }
        if (ActiveViewportTouches.Num() < 2)
        {
            PreviousPinchDistance = 0.0f;
        }
        if (ActiveViewportTouches.Num() == 0)
        {
            bWasTwoFingerPinch = false;
        }
    }

    return true;
}
