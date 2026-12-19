#pragma once

#include "CoreMinimal.h"
#include "Framework/SlateDelegates.h"
#include "Widgets/SCompoundWidget.h"
#include "ArkVoyageTypes.h"

class AArkVoyagePlayerController;
class AArkCameraPawn;
class SVerticalBox;

class SArkVoyageHUDWidget : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SArkVoyageHUDWidget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<AArkVoyagePlayerController>, Controller)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs);
    virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;
    void SetStarMapDrawerOpen(bool bOpen);
    void SetStarMapTab(int32 TabIndex) { StarMapTabIndex = FMath::Clamp(TabIndex, 0, 2); }
    void SetFullscreenMode(bool bFullscreen);
    bool IsFullscreenMode() const { return bCleanPhotoMode; }
    void SetHudCollapsed(bool bCollapseRibbon, bool bCollapseControls);
    bool HasOpenPanel() const;
    void ClosePanel(bool bResumeCruise);
    void CancelPanelResume() { bResumeAfterPanel = false; }

private:
    enum class EPanel { None, StarMap, Optics, Archive };
    void SetPanel(EPanel Panel);
    void UpdateLayout(FVector2D LocalSize);
    float GetResponsiveScale() const { return HudScale; }
    float GetFixedScale() const { return 100.f / ButtonPercent; }
    float GetPanelScale() const;
    FMargin GetEdgeMargin() const { return EdgeMargin; }
    FMargin GetToastMargin() const;
    TSharedRef<SWidget> BuildSizePicker();
    void SetButtonPercent(int32 Percent);
    AArkCameraPawn* GetView() const;
    TSharedRef<SWidget> BuildCabinHud();
    TSharedRef<SWidget> BuildSuitAngles();
    TSharedRef<SWidget> BuildCabinGuide();

    TSharedRef<SWidget> BuildSectorPill(EArkSectorKind Sector, const FString& Label, float Width = 58.0f);
    TSharedRef<SWidget> BuildStarMapMissionButton(EArkSectorKind Sector, const FString& Label, float Width = 108.0f);
    TSharedRef<SWidget> BuildSolarBodyButton(EArkSolarBody Body, const FString& CustomLabel = FString(), float Width = 96.0f, float Height = 34.0f, int32 FontSize = 12);
    TSharedRef<SWidget> BuildGalacticBodyButton(EArkGalacticBody Body, const FString& CustomLabel, float Width = 122.0f, float Height = 34.0f, int32 FontSize = 12);
    TSharedRef<SWidget> BuildExtragalacticBodyButton(EArkExtragalacticBody Body, const FString& CustomLabel, float Width = 122.0f, float Height = 36.0f, int32 FontSize = 12);
    TSharedRef<SWidget> BuildSolarRibbonPill(EArkSolarBody Body, const FString& ShortLabel, float Width = 50.0f);
    TSharedRef<SWidget> BuildGalacticRibbonPill(EArkGalacticBody Body, const FString& ShortLabel, float Width = 46.0f);
    TSharedRef<SWidget> BuildExtragalacticRibbonPill(EArkExtragalacticBody Body, const FString& ShortLabel, float Width = 56.0f);
    TSharedRef<SWidget> BuildActionButton(
        TAttribute<FText> LabelAttr,
        FOnClicked OnClick,
        TAttribute<FSlateColor> BgColor,
        TAttribute<FSlateColor> BorderColor,
        float MinWidth = 72.0f,
        float MinHeight = 36.0f,
        int32 FontSize = 13,
        FSimpleDelegate Pressed = {},
        FSimpleDelegate Released = {});
    void RebuildArchiveList();

    FText GetTelemetryText() const;
    FText GetObjectiveText() const;
    FText GetToastText() const;
    FText GetLockLabel() const;
    FText GetFocalLabel() const;
    FText GetWavebandLabel() const;
    FText GetZoomLabel() const;
    FText GetShutterLabel() const;
    FText GetArchiveButtonLabel() const;
    FText GetProbeLightLabel() const;
    FText GetStarfieldLabel() const;
    FText GetHabitatLightLabel() const;
    FText GetResolutionLabel() const;
    FText GetSolarProgressLabel() const;
    FText GetGalacticProgressLabel() const;
    FText GetExtragalacticProgressLabel() const;
    FText GetRibbonToggleLabel() const;
    FText GetControlsToggleLabel() const;
    FText GetG02BaselineLabel() const;
    FText GetG04DeployLabel() const;
    FText GetX09LockArcLabel() const;

    EVisibility GetMainHudVisibility() const;
    EVisibility GetBottomControlsVisibility() const;
    EVisibility GetRibbonToggleVisibility() const;
    EVisibility GetMoveStickVisibility() const;
    EVisibility GetLockButtonVisibility() const;
    EVisibility GetAltitudeVisibility() const;
    EVisibility GetZoomQuickBarVisibility() const;
    EVisibility GetS01SunBandVisibility() const;
    EVisibility GetS15QuickControlsVisibility() const;
    EVisibility GetG02QuickControlsVisibility() const;
    EVisibility GetG04QuickControlsVisibility() const;
    EVisibility GetX09QuickControlsVisibility() const;
    EVisibility GetCrosshairVisibility() const;
    EVisibility GetToastVisibility() const;
    EVisibility GetStarMapDrawerVisibility() const;
    EVisibility GetSolarTabVisibility() const;
    EVisibility GetGalacticTabVisibility() const;
    EVisibility GetExtragalacticTabVisibility() const;
    EVisibility GetSolarRibbonVisibility() const;
    EVisibility GetGalacticRibbonVisibility() const;
    EVisibility GetExtragalacticRibbonVisibility() const;
    EVisibility GetOpticsDrawerVisibility() const;
    EVisibility GetArchiveDrawerVisibility() const;
    FSlateColor GetToastBgColor() const;
    FSlateColor GetLockBgColor() const;
    FSlateColor GetShutterBgColor() const;
    FSlateColor GetShutterFlashColor() const;
    EVisibility GetShutterFlashVisibility() const;

    int32 ButtonPercent = 100;
    float HudScale = 1.f;
    FMargin EdgeMargin = FMargin(0.f);
    FVector2D Available = FVector2D::ZeroVector;
    TWeakObjectPtr<AArkVoyagePlayerController> OwnerController;
    TSharedPtr<SVerticalBox> ArchiveListBox;
    bool bCleanPhotoMode = false;
    bool bRibbonExpanded = false;
    bool bControlsExpanded = true;
    bool bStarMapDrawerOpen = false;
    int32 StarMapTabIndex = 0;
    bool bOpticsDrawerOpen = false;
    bool bArchiveDrawerOpen = false;
    bool bResumeAfterPanel = false;
    int32 LastArchiveCount = -1;
};
