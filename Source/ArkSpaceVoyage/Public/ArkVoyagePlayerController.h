#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "ArkVoyageTypes.h"
#include "ArkVoyagePlayerController.generated.h"

class AArkCameraPawn;
class SArkVoyageHUDWidget;

UCLASS()
class ARKSPACEVOYAGE_API AArkVoyagePlayerController : public APlayerController
{
    GENERATED_BODY()

public:
    AArkVoyagePlayerController();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void PlayerTick(float DeltaTime) override;
    virtual bool InputTouch(const FTouchId TouchId, const ETouchType::Type Type, const FVector2D& TouchLocation, const float Force, const uint64 Timestamp) override;
    virtual bool InputKey(const FInputKeyEventArgs& Params) override;
    virtual void FlushPressedKeys() override;

    AArkCameraPawn* GetArkPawn() const;
    void SwitchToSector(EArkSectorKind TargetSector);
    UFUNCTION(BlueprintCallable, Category = "ArkSolar")
    void WarpToSolarBody(EArkSolarBody TargetBody);
    UFUNCTION(BlueprintCallable, Category = "ArkSolar")
    void StepSolarBody(int32 Delta);
    UFUNCTION(BlueprintCallable, Category = "ArkGalactic")
    void WarpToGalacticBody(EArkGalacticBody TargetBody);
    UFUNCTION(BlueprintCallable, Category = "ArkGalactic")
    void StepGalacticBody(int32 Delta);
    UFUNCTION(BlueprintCallable, Category = "ArkExtragalactic")
    void WarpToExtragalacticBody(EArkExtragalacticBody TargetBody);
    UFUNCTION(BlueprintCallable, Category = "ArkExtragalactic")
    void StepExtragalacticBody(int32 Delta);
    UFUNCTION(BlueprintCallable, Category = "ArkHUD")
    void SetStarMapOpen(bool bOpen);
    UFUNCTION(BlueprintCallable, Category = "ArkHUD")
    void SetStarMapTab(int32 TabIndex);
    UFUNCTION(BlueprintCallable, Category = "ArkHUD")
    void SetFullscreenMode(bool bFullscreen);
    UFUNCTION(BlueprintCallable, Category = "ArkHUD")
    void SetHudCollapsed(bool bCollapseRibbon, bool bCollapseControls);
    UFUNCTION(BlueprintCallable, Category = "ArkHUD")
    void ActivateVoyageAction();
    UFUNCTION(BlueprintCallable, Category = "ArkHUD")
    void ToggleBoarding();
    UFUNCTION(BlueprintPure, Category = "ArkHUD")
    FString GetVoyageActionLabel() const;
    UFUNCTION(BlueprintCallable, Category = "ArkHUD")
    void ReplayArchivePhoto(int32 ArchiveIndex);
    float GetSmoothedFps() const { return SmoothedFps; }
    void ClearDrivingInput();
    uint32 GetDrivingInputGeneration() const { return DrivingInputGeneration; }

private:
    void MountMobileHUD();
    void UnmountMobileHUD();
    void HandleDesktopFallbackInput();
    void SuspendForInterruption();
    void InterruptPhoto();
    void PrepareForTravel();
    bool IsCurrentMap(const FString& MapPath) const;
    TOptional<EArkSolarBody> GetGuidedDestination() const;

    FString PendingSectorPath;
    uint32 DrivingInputGeneration = 0;
    TSharedPtr<struct FArkRouteStats> RouteStats;
    bool bBackKeyHandled = false;
    TSharedPtr<SArkVoyageHUDWidget> MobileHUDWidget;
    TSharedPtr<SWidget> ViewportWidgetWrapper;

    TMap<FTouchId, FVector2D> ActiveViewportTouches;
    FVector2D SingleTouchStartPos = FVector2D::ZeroVector;
    float SingleTouchTotalMove = 0.0f;
    float PreviousPinchDistance = 0.0f;
    bool bWasTwoFingerPinch = false;

    bool bDesktopDragging = false;
    FVector2D LastMousePos = FVector2D::ZeroVector;
    double LastQuickTapTimeSec = -10.0;
    FVector2D LastQuickTapPos = FVector2D::ZeroVector;
    double LastDesktopClickTimeSec = -10.0;
    FVector2D LastDesktopClickPos = FVector2D::ZeroVector;
    float SmoothedFps = 60.0f;
};
