#pragma once

#include "CoreMinimal.h"
#include "Framework/SlateDelegates.h"
#include "Widgets/SCompoundWidget.h"
#include "ArkVoyageTypes.h"

class AArkVoyagePlayerController;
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
    float GetResponsiveScale() const;

    TSharedRef<SWidget> BuildSectorPill(EArkSectorKind Sector, const FString& Label, float Width = 76.0f);
    TSharedRef<SWidget> BuildStarMapMissionButton(EArkSectorKind Sector, const FString& Label, float Width = 118.0f);
    TSharedRef<SWidget> BuildSolarBodyButton(EArkSolarBody Body, const FString& CustomLabel = FString(), float Width = 104.0f, float Height = 40.0f, int32 FontSize = 13);
    TSharedRef<SWidget> BuildGalacticBodyButton(EArkGalacticBody Body, const FString& CustomLabel, float Width = 134.0f, float Height = 40.0f, int32 FontSize = 13);
    TSharedRef<SWidget> BuildExtragalacticBodyButton(EArkExtragalacticBody Body, const FString& CustomLabel, float Width = 134.0f, float Height = 42.0f, int32 FontSize = 13);
    TSharedRef<SWidget> BuildSolarRibbonPill(EArkSolarBody Body, const FString& ShortLabel, float Width = 62.0f);
    TSharedRef<SWidget> BuildGalacticRibbonPill(EArkGalacticBody Body, const FString& ShortLabel, float Width = 54.0f);
    TSharedRef<SWidget> BuildExtragalacticRibbonPill(EArkExtragalacticBody Body, const FString& ShortLabel, float Width = 68.0f);
    TSharedRef<SWidget> BuildActionButton(
        TAttribute<FText> LabelAttr,
        FOnClicked OnClick,
        TAttribute<FSlateColor> BgColor,
        TAttribute<FSlateColor> BorderColor,
        float MinWidth = 84.0f,
        float MinHeight = 48.0f,
        int32 FontSize = 17);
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

    TWeakObjectPtr<AArkVoyagePlayerController> OwnerController;
    TSharedPtr<SVerticalBox> ArchiveListBox;
    bool bCleanPhotoMode = false;
    bool bRibbonExpanded = true;
    bool bControlsExpanded = true;
    bool bStarMapDrawerOpen = false;
    int32 StarMapTabIndex = 0;
    bool bOpticsDrawerOpen = false;
    bool bArchiveDrawerOpen = false;
    bool bResumeAfterPanel = false;
    int32 LastArchiveCount = -1;
};
