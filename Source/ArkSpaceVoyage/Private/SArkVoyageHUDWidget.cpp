#include "SArkVoyageHUDWidget.h"

#include "ArkCameraPawn.h"
#include "ArkSurveySubsystem.h"
#include "ArkVoyagePlayerController.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "RHI.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Layout/SUniformGridPanel.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
    const FLinearColor PanelBg(0.045f, 0.072f, 0.125f, 0.84f);
    const FLinearColor PanelBorder(0.42f, 0.60f, 0.78f, 0.65f);
    const FLinearColor AccentAmber(0.84f, 0.52f, 0.14f, 0.94f);
    const FLinearColor AccentAmberBorder(1.0f, 0.78f, 0.36f, 0.92f);
    const FLinearColor AccentCyan(0.14f, 0.54f, 0.72f, 0.92f);
    const FLinearColor AccentCyanBorder(0.45f, 0.85f, 1.0f, 0.90f);
    const FLinearColor ShutterReady(0.14f, 0.68f, 0.42f, 0.95f);
    const FLinearColor BrakeRed(0.70f, 0.18f, 0.15f, 0.90f);
    const FLinearColor BrakeBorder(1.0f, 0.48f, 0.42f, 0.85f);
    const FLinearColor TextPrimary(0.96f, 0.98f, 1.0f, 1.0f);
    const FLinearColor TextMuted(0.76f, 0.85f, 0.94f, 1.0f);

    FSlateFontInfo MakeArkFont(int32 Size, bool bBold = true)
    {
        return FCoreStyle::GetDefaultFontStyle(bBold ? "Bold" : "Regular", Size);
    }

    class SArkVirtualStick : public SCompoundWidget
    {
    public:
        SLATE_BEGIN_ARGS(SArkVirtualStick) {}
            SLATE_ARGUMENT(TWeakObjectPtr<AArkVoyagePlayerController>, Controller)
        SLATE_END_ARGS()

        void Construct(const FArguments& InArgs)
        {
            OwnerController = InArgs._Controller;
            ChildSlot
            [
                SNew(SBox)
                .WidthOverride(158.0f)
                .HeightOverride(158.0f)
                [
                    SNew(SOverlay)
                    + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 6, 0, 0)
                    [ SNew(STextBlock).Text(FText::FromString(TEXT("前"))).Font(MakeArkFont(13)).ColorAndOpacity(FLinearColor(0.85f, 0.92f, 1.0f, 0.75f)) ]
                    + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 6)
                    [ SNew(STextBlock).Text(FText::FromString(TEXT("后"))).Font(MakeArkFont(13)).ColorAndOpacity(FLinearColor(0.85f, 0.92f, 1.0f, 0.75f)) ]
                    + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(8, 0, 0, 0)
                    [ SNew(STextBlock).Text(FText::FromString(TEXT("左"))).Font(MakeArkFont(13)).ColorAndOpacity(FLinearColor(0.85f, 0.92f, 1.0f, 0.75f)) ]
                    + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Center).Padding(0, 0, 8, 0)
                    [ SNew(STextBlock).Text(FText::FromString(TEXT("右"))).Font(MakeArkFont(13)).ColorAndOpacity(FLinearColor(0.85f, 0.92f, 1.0f, 0.75f)) ]
                ]
            ];
        }

        virtual FReply OnTouchStarted(const FGeometry& MyGeometry, const FPointerEvent& InTouchEvent) override
        {
            bActive = true;
            ActivePointerIndex = InTouchEvent.GetPointerIndex();
            if (auto* PC = OwnerController.Get()) InputGeneration = PC->GetDrivingInputGeneration();
            UpdateStick(MyGeometry, InTouchEvent.GetScreenSpacePosition());
            return FReply::Handled().CaptureMouse(SharedThis(this));
        }

        virtual FReply OnTouchMoved(const FGeometry& MyGeometry, const FPointerEvent& InTouchEvent) override
        {
            if (bActive && InTouchEvent.GetPointerIndex() == ActivePointerIndex)
            {
                UpdateStick(MyGeometry, InTouchEvent.GetScreenSpacePosition());
                return FReply::Handled();
            }
            return FReply::Unhandled();
        }

        virtual FReply OnTouchEnded(const FGeometry& MyGeometry, const FPointerEvent& InTouchEvent) override
        {
            if (bActive && InTouchEvent.GetPointerIndex() == ActivePointerIndex)
            {
                ReleaseStick();
                return FReply::Handled().ReleaseMouseCapture();
            }
            return FReply::Unhandled();
        }

        virtual FReply OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
        {
            bActive = true;
            ActivePointerIndex = MouseEvent.GetPointerIndex();
            if (auto* PC = OwnerController.Get()) InputGeneration = PC->GetDrivingInputGeneration();
            UpdateStick(MyGeometry, MouseEvent.GetScreenSpacePosition());
            return FReply::Handled().CaptureMouse(SharedThis(this));
        }

        virtual FReply OnMouseMove(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
        {
            if (bActive && MouseEvent.GetPointerIndex() == ActivePointerIndex)
            {
                UpdateStick(MyGeometry, MouseEvent.GetScreenSpacePosition());
                return FReply::Handled();
            }
            return FReply::Unhandled();
        }

        virtual FReply OnMouseButtonUp(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
        {
            if (bActive && MouseEvent.GetPointerIndex() == ActivePointerIndex)
            {
                ReleaseStick();
                return FReply::Handled().ReleaseMouseCapture();
            }
            return FReply::Unhandled();
        }

        virtual void OnMouseCaptureLost(const FCaptureLostEvent& CaptureLostEvent) override { ReleaseStick(); }

        virtual int32 OnPaint(
            const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
            FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
        {
            const FVector2D Size = AllottedGeometry.GetLocalSize();
            const FVector2D Center = Size * 0.5f;
            const float OuterR = FMath::Min(Size.X, Size.Y) * 0.47f;
            const float KnobR = OuterR * 0.36f;

            TArray<FVector2D> RingPts;
            constexpr int32 Segs = 44;
            RingPts.Reserve(Segs + 1);
            for (int32 i = 0; i <= Segs; ++i)
            {
                const float Ang = (2.0f * PI * i) / Segs;
                RingPts.Add(Center + FVector2D(FMath::Cos(Ang) * OuterR, FMath::Sin(Ang) * OuterR));
            }
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), RingPts, ESlateDrawEffect::None,
                bActive ? FLinearColor(0.98f, 0.72f, 0.30f, 0.85f) : FLinearColor(0.65f, 0.82f, 0.98f, 0.65f), true, 2.8f);

            const TArray<FVector2D> CrossH = { Center - FVector2D(OuterR * 0.28f, 0.0f), Center + FVector2D(OuterR * 0.28f, 0.0f) };
            const TArray<FVector2D> CrossV = { Center - FVector2D(0.0f, OuterR * 0.28f), Center + FVector2D(0.0f, OuterR * 0.28f) };
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), CrossH, ESlateDrawEffect::None, FLinearColor(0.70f, 0.84f, 0.98f, 0.32f), true, 1.5f);
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), CrossV, ESlateDrawEffect::None, FLinearColor(0.70f, 0.84f, 0.98f, 0.32f), true, 1.5f);

            const FVector2D KnobCenter = Center + FVector2D(StickValue.X, -StickValue.Y) * (OuterR * 0.56f);
            TArray<FVector2D> KnobPts;
            KnobPts.Reserve(29);
            for (int32 i = 0; i <= 28; ++i)
            {
                const float Ang = (2.0f * PI * i) / 28.0f;
                KnobPts.Add(KnobCenter + FVector2D(FMath::Cos(Ang) * KnobR, FMath::Sin(Ang) * KnobR));
            }
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(), KnobPts, ESlateDrawEffect::None,
                bActive ? FLinearColor(1.0f, 0.72f, 0.26f, 0.98f) : FLinearColor(0.86f, 0.94f, 1.0f, 0.84f), true, 4.0f);

            return SCompoundWidget::OnPaint(Args, AllottedGeometry, MyCullingRect, OutDrawElements, LayerId + 2, InWidgetStyle, bParentEnabled);
        }

    private:
        void UpdateStick(const FGeometry& Geom, const FVector2D& ScreenPos)
        {
            if (auto* PC = OwnerController.Get(); !PC || InputGeneration != PC->GetDrivingInputGeneration())
            {
                ReleaseStick();
                return;
            }
            const FVector2D LocalPos = Geom.AbsoluteToLocal(ScreenPos);
            const FVector2D Size = Geom.GetLocalSize();
            const FVector2D Center = Size * 0.5f;
            const float Radius = FMath::Max(16.0f, FMath::Min(Size.X, Size.Y) * 0.40f);
            const FVector2D Offset = (LocalPos - Center) / Radius;
            StickValue = FVector2D(Offset.X, -Offset.Y).GetClampedToMaxSize(1.0f);
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn()) Pawn->SetMoveStickInput(StickValue);
        }

        void ReleaseStick()
        {
            bActive = false;
            ActivePointerIndex = INDEX_NONE;
            StickValue = FVector2D::ZeroVector;
            if (AArkVoyagePlayerController* PC = OwnerController.Get(); PC && InputGeneration == PC->GetDrivingInputGeneration())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn()) Pawn->SetMoveStickInput(FVector2D::ZeroVector);
        }

        TWeakObjectPtr<AArkVoyagePlayerController> OwnerController;
        FVector2D StickValue = FVector2D::ZeroVector;
        bool bActive = false;
        uint32 ActivePointerIndex = INDEX_NONE;
        uint32 InputGeneration = 0;
    };
}

float SArkVoyageHUDWidget::GetResponsiveScale() const
{
    if (GEngine && GEngine->GameViewport)
    {
        FVector2D ViewportSize = FVector2D::ZeroVector;
        GEngine->GameViewport->GetViewportSize(ViewportSize);
        if (ViewportSize.Y > 100.0f)
        {
            return FMath::Clamp(ViewportSize.Y / 560.0f, 1.0f, 2.8f);
        }
    }
    return 1.25f;
}

void SArkVoyageHUDWidget::Construct(const FArguments& InArgs)
{
    OwnerController = InArgs._Controller;

    // 构建「★ 星图」左侧太阳系无裁切分栏面板（零滚动，一屏全显：全景 + 太阳 + 八大行星 + 7 卫星/冥王星）
    TSharedRef<SVerticalBox> SolarPanel = SNew(SVerticalBox)
        .Visibility(this, &SArkVoyageHUDWidget::GetSolarTabVisibility)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
        [
            SNew(STextBlock)
            .Text(this, &SArkVoyageHUDWidget::GetSolarProgressLabel)
            .Font(MakeArkFont(13, true))
            .ColorAndOpacity(FLinearColor(0.48f, 0.88f, 1.0f, 1.0f))
        ]
        // 第1行：太阳系全景 + 太阳 + 四颗类地内行星（水、金、地、火）
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S00_Overview, TEXT("★ 全景"), 88.0f, 36.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S01_Sun, TEXT("S01 太阳"), 88.0f, 36.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S02_Mercury, TEXT("S02 水星"), 88.0f, 36.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S03_Venus, TEXT("S03 金星"), 88.0f, 36.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S04_Earth, TEXT("S04 地球"), 88.0f, 36.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth()
            [ BuildSolarBodyButton(EArkSolarBody::S06_Mars, TEXT("S06 火星"), 88.0f, 36.0f, 13) ]
        ]
        // 第2行：四颗外太阳系巨行星（木星、土星、天王星、海王星）
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S07_Jupiter, TEXT("S07 木星"), 134.0f, 36.0f, 14) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S10_Saturn, TEXT("S10 土星"), 134.0f, 36.0f, 14) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S11_Uranus, TEXT("S11 天王星"), 134.0f, 36.0f, 14) ]
            + SHorizontalBox::Slot().AutoWidth()
            [ BuildSolarBodyButton(EArkSolarBody::S12_Neptune, TEXT("S12 海王星"), 134.0f, 36.0f, 14) ]
        ]
        // 第3行：主要卫星（月球、木卫一、木卫二、土卫二）
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S05_Moon, TEXT("S05 月球"), 134.0f, 36.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S08_Io, TEXT("S08 木卫一"), 134.0f, 36.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S09_Europa, TEXT("S09 木卫二"), 134.0f, 36.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth()
            [ BuildSolarBodyButton(EArkSolarBody::S14_Enceladus, TEXT("S14 土卫二"), 134.0f, 36.0f, 13) ]
        ]
        // 第4行：主要卫星与矮行星（土卫六、海卫一、冥王星）
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S15_Titan, TEXT("S15 土卫六"), 134.0f, 36.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildSolarBodyButton(EArkSolarBody::S13_Triton, TEXT("S13 海卫一"), 134.0f, 36.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth()
            [ BuildSolarBodyButton(EArkSolarBody::S16_Pluto, TEXT("S16 冥王星"), 134.0f, 36.0f, 13) ]
        ];

    // 构建「★ 星图」左侧银河系 12 奇观无裁切分栏面板（第三幕邻星/星团 + 第四幕星云/银心黑洞）
    TSharedRef<SVerticalBox> GalacticPanel = SNew(SVerticalBox)
        .Visibility(this, &SArkVoyageHUDWidget::GetGalacticTabVisibility)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
        [
            SNew(STextBlock)
            .Text(this, &SArkVoyageHUDWidget::GetGalacticProgressLabel)
            .Font(MakeArkFont(13, true))
            .ColorAndOpacity(FLinearColor(0.66f, 0.80f, 1.0f, 1.0f))
        ]
        // 第三幕：邻星与银河星团
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildGalacticBodyButton(EArkGalacticBody::G01_Proxima, TEXT("G01 比邻星"), 134.0f, 40.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildGalacticBodyButton(EArkGalacticBody::G02_Sirius, TEXT("G02 天狼双星"), 134.0f, 40.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildGalacticBodyButton(EArkGalacticBody::G03_Pleiades, TEXT("G03 昴星团"), 134.0f, 40.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth()
            [ BuildGalacticBodyButton(EArkGalacticBody::G07_M13, TEXT("G07 武仙 M13"), 134.0f, 40.0f, 13) ]
        ]
        // 第四幕（上）：四大星云奇观
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildGalacticBodyButton(EArkGalacticBody::G04_OrionM42, TEXT("G04 猎户 M42"), 134.0f, 40.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildGalacticBodyButton(EArkGalacticBody::G05_CrabM1, TEXT("G05 蟹状星云"), 134.0f, 40.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildGalacticBodyButton(EArkGalacticBody::G06_RingM57, TEXT("G06 环状星云"), 134.0f, 40.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth()
            [ BuildGalacticBodyButton(EArkGalacticBody::G08_Pillars, TEXT("G08 创生之柱"), 134.0f, 40.0f, 13) ]
        ]
        // 第四幕（下）：暗尘墙、原行星盘与银心超大质量黑洞
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildGalacticBodyButton(EArkGalacticBody::G09_Horsehead, TEXT("G09 马头星云"), 134.0f, 40.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildGalacticBodyButton(EArkGalacticBody::G10_Homunculus, TEXT("G10 人像星云"), 134.0f, 40.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildGalacticBodyButton(EArkGalacticBody::G11_HLTau, TEXT("G11 金牛 HL"), 134.0f, 40.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth()
            [ BuildGalacticBodyButton(EArkGalacticBody::G12_SgrA, TEXT("G12 人马座 A*"), 134.0f, 40.0f, 13) ]
        ];

    // 构建「★ 星图」左侧河外星系 8 大星系无裁切分栏面板（第五幕真三维河外星系群）
    TSharedRef<SVerticalBox> ExtragalacticPanel = SNew(SVerticalBox)
        .Visibility(this, &SArkVoyageHUDWidget::GetExtragalacticTabVisibility)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
        [
            SNew(STextBlock)
            .Text(this, &SArkVoyageHUDWidget::GetExtragalacticProgressLabel)
            .Font(MakeArkFont(13, true))
            .ColorAndOpacity(FLinearColor(0.84f, 0.72f, 1.0f, 1.0f))
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildExtragalacticBodyButton(EArkExtragalacticBody::X01_Andromeda, TEXT("X01 仙女座 M31"), 134.0f, 46.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildExtragalacticBodyButton(EArkExtragalacticBody::X02_Whirlpool, TEXT("X02 涡状 M51"), 134.0f, 46.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildExtragalacticBodyButton(EArkExtragalacticBody::X03_Needle, TEXT("X03 针状星系"), 134.0f, 46.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth()
            [ BuildExtragalacticBodyButton(EArkExtragalacticBody::X04_CigarM82, TEXT("X04 雪茄 M82"), 134.0f, 46.0f, 13) ]
        ]
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildExtragalacticBodyButton(EArkExtragalacticBody::X05_LMC, TEXT("X05 大麦哲伦云"), 134.0f, 46.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildExtragalacticBodyButton(EArkExtragalacticBody::X06_Antennae, TEXT("X06 触须星系"), 134.0f, 46.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
            [ BuildExtragalacticBodyButton(EArkExtragalacticBody::X07_CentaurusA, TEXT("X07 半人马座 A"), 134.0f, 46.0f, 13) ]
            + SHorizontalBox::Slot().AutoWidth()
            [ BuildExtragalacticBodyButton(EArkExtragalacticBody::X09_SMACS0723, TEXT("X09 SMACS0723"), 134.0f, 46.0f, 13) ]
        ];

    ChildSlot
    [
        SNew(SDPIScaler)
        .DPIScale(this, &SArkVoyageHUDWidget::GetResponsiveScale)
        [
            SNew(SOverlay)
            .Visibility(EVisibility::SelfHitTestInvisible)

            // 拍照快门闪白
            + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
            [
                SNew(SBorder)
                .Visibility(this, &SArkVoyageHUDWidget::GetShutterFlashVisibility)
                .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                .BorderBackgroundColor(this, &SArkVoyageHUDWidget::GetShutterFlashColor)
            ]

            // 中心精密光学准星（仅在 K09 裂冰 / X09 引力透镜配对时显示，全屏隐藏）
            + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
            [
                SNew(SBox)
                .Visibility(this, &SArkVoyageHUDWidget::GetCrosshairVisibility)
                [
                    SNew(STextBlock)
                    .Text(FText::FromString(TEXT("┼")))
                    .Font(MakeArkFont(28, false))
                    .ColorAndOpacity(FLinearColor(0.45f, 0.92f, 1.0f, 0.85f))
                ]
            ]

            // 全局顶中自动渐隐提示条（独立于主 HUD，常态位于天体栏正下方绝不遮挡按键，全屏时顶部居中提示 2.5s 后归零）
            + SOverlay::Slot()
            .HAlign(HAlign_Center)
            .VAlign(VAlign_Top)
            .Padding(TAttribute<FMargin>::CreateLambda([this]() {
                if (bCleanPhotoMode) return FMargin(0.0f, 22.0f, 0.0f, 0.0f);
                const AArkVoyagePlayerController* PC = OwnerController.Get();
                const AArkCameraPawn* CameraPawn = PC ? PC->GetArkPawn() : nullptr;
                const bool bTourRibbon = bRibbonExpanded && CameraPawn &&
                    (CameraPawn->HasLocalTour() || CameraPawn->HasDeepPath());
                return FMargin(0.0f, bTourRibbon ? 165.0f : 108.0f, 0.0f, 0.0f);
            }))
            [
                SNew(SBorder)
                .Visibility(this, &SArkVoyageHUDWidget::GetToastVisibility)
                .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                .BorderBackgroundColor(this, &SArkVoyageHUDWidget::GetToastBgColor)
                .Padding(FMargin(18.0f, 10.0f))
                [
                    SNew(STextBlock)
                    .Text(this, &SArkVoyageHUDWidget::GetToastText)
                    .Font(MakeArkFont(16, true))
                    .ColorAndOpacity(TextPrimary)
                ]
            ]

            // 主 HUD（点击「全屏」后 100% 隐藏全部实体按键与面板，双击屏幕任意处即恢复！）
            + SOverlay::Slot()
            .Padding(FMargin(16.0f, 10.0f, 16.0f, 12.0f))
            [
                SNew(SVerticalBox)
                .Visibility(this, &SArkVoyageHUDWidget::GetMainHudVisibility)

                // 顶部栏：星图 + 四大航区（母港/太阳系/银河系/河外）+ 天体栏收放 + 右侧设置/星碑/操控收放/全屏
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(SHorizontalBox)
                    .Visibility(EVisibility::SelfHitTestInvisible)

                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                        [
                            BuildActionButton(
                                FText::FromString(TEXT("★ 星图")),
                                FOnClicked::CreateLambda([this]() {
                                    SetStarMapDrawerOpen(!bStarMapDrawerOpen);
                                    return FReply::Handled();
                                }),
                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(bStarMapDrawerOpen ? AccentAmber : AccentCyan); }),
                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(bStarMapDrawerOpen ? AccentAmberBorder : AccentCyanBorder); }),
                                90.0f, 44.0f, 16)
                        ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                        [ BuildSectorPill(EArkSectorKind::Mooring_E04, TEXT("母港"), 66.0f) ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                        [ BuildSectorPill(EArkSectorKind::SolarSystem_Cruise, TEXT("太阳系"), 78.0f) ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                        [ BuildSectorPill(EArkSectorKind::Galactic_Cruise, TEXT("银河系"), 78.0f) ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                        [ BuildSectorPill(EArkSectorKind::Extragalactic_Cruise, TEXT("河外"), 66.0f) ]
                        + SHorizontalBox::Slot().AutoWidth()
                        [
                            SNew(SBox)
                            .Visibility(this, &SArkVoyageHUDWidget::GetRibbonToggleVisibility)
                            [
                                BuildActionButton(
                                    TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetRibbonToggleLabel),
                                    FOnClicked::CreateLambda([this]() {
                                        bRibbonExpanded = !bRibbonExpanded;
                                        return FReply::Handled();
                                    }),
                                    TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(bRibbonExpanded ? PanelBg : FLinearColor(0.10f, 0.24f, 0.36f, 0.90f)); }),
                                    FSlateColor(AccentCyanBorder), 84.0f, 44.0f, 14)
                            ]
                        ]
                    ]

                    + SHorizontalBox::Slot().FillWidth(1.0f)
                    [ SNew(SSpacer).Visibility(EVisibility::SelfHitTestInvisible) ]

                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                    [
                        SNew(SHorizontalBox)

                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)
                        [
                            SNew(SBorder)
                            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                            .BorderBackgroundColor(PanelBg)
                            .Padding(FMargin(8.0f, 7.0f))
                            [
                                SNew(STextBlock)
                                .Text(this, &SArkVoyageHUDWidget::GetTelemetryText)
                                .Font(MakeArkFont(12, false))
                                .ColorAndOpacity(TextMuted)
                            ]
                        ]

                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                        [
                            BuildActionButton(
                                FText::FromString(TEXT("设置")),
                                FOnClicked::CreateLambda([this]() {
                                    SetPanel(bOpticsDrawerOpen ? EPanel::None : EPanel::Optics);
                                    return FReply::Handled();
                                }),
                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(bOpticsDrawerOpen ? AccentAmber : PanelBg); }),
                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(bOpticsDrawerOpen ? AccentAmberBorder : PanelBorder); }),
                                66.0f, 44.0f, 15)
                        ]

                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                        [
                            BuildActionButton(
                                TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetArchiveButtonLabel),
                                FOnClicked::CreateLambda([this]() {
                                    SetPanel(bArchiveDrawerOpen ? EPanel::None : EPanel::Archive);
                                    return FReply::Handled();
                                }),
                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(bArchiveDrawerOpen ? AccentAmber : PanelBg); }),
                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(bArchiveDrawerOpen ? AccentAmberBorder : PanelBorder); }),
                                84.0f, 44.0f, 15)
                        ]

                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                        [
                            BuildActionButton(
                                TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetControlsToggleLabel),
                                FOnClicked::CreateLambda([this]() {
                                    bControlsExpanded = !bControlsExpanded;
                                    return FReply::Handled();
                                }),
                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(bControlsExpanded ? PanelBg : AccentCyan); }),
                                FSlateColor(AccentCyanBorder), 78.0f, 44.0f, 15)
                        ]

                        + SHorizontalBox::Slot().AutoWidth()
                        [
                            BuildActionButton(
                                FText::FromString(TEXT("全屏")),
                                FOnClicked::CreateLambda([this]() {
                                    SetFullscreenMode(true);
                                    return FReply::Handled();
                                }),
                                FSlateColor(PanelBg), FSlateColor(AccentAmberBorder), 66.0f, 44.0f, 15)
                        ]
                    ]
                ]

                // 引导航站、航行和放出观察机共用同一触控位置，翻阅面板时让出驾驶区。
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)
                [
                    SNew(SBox)
                    .Visibility_Lambda([this]() {
                        const auto* PC = OwnerController.Get();
                        return PC && !HasOpenPanel() && !PC->GetVoyageActionLabel().IsEmpty()
                            ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
                    })
                    .Padding(FMargin(0, 6, 0, 0))
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth()
                        [
                            SNew(SBox).MinDesiredWidth(170.0f).HeightOverride(44.0f)
                            [
                                SNew(SButton)
                                .IsFocusable(false)
                                .ButtonColorAndOpacity(AccentAmber)
                                .HAlign(HAlign_Center).VAlign(VAlign_Center)
                                .OnClicked_Lambda([this]() {
                                    if (auto* PC = OwnerController.Get()) PC->ActivateVoyageAction();
                                    return FReply::Handled();
                                })
                                [
                                    SNew(STextBlock).Font(MakeArkFont(17)).ColorAndOpacity(TextPrimary)
                                    .Text_Lambda([this]() {
                                        const auto* PC = OwnerController.Get();
                                        return PC ? FText::FromString(PC->GetVoyageActionLabel()) : FText::GetEmpty();
                                    })
                                ]
                            ]
                        ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(8, 0, 0, 0)
                        [
                            SNew(SBox).HeightOverride(44.0f)
                            .Visibility_Lambda([this]() {
                                const auto* PC = OwnerController.Get();
                                const auto* Pawn = PC ? PC->GetArkPawn() : nullptr;
                                return Pawn && Pawn->HasRegionView() && Pawn->HasDeepPath()
                                    ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
                            })
                            [
                                BuildActionButton(
                                    TAttribute<FText>::CreateLambda([this]() {
                                        const auto* PC = OwnerController.Get();
                                        const auto* Pawn = PC ? PC->GetArkPawn() : nullptr;
                                        return Pawn ? FText::FromString(Pawn->GetDeepActionLabel()) : FText::GetEmpty();
                                    }),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get())
                                        {
                                            if (auto* Pawn = PC->GetArkPawn()) Pawn->BeginDeepTour();
                                        }
                                        return FReply::Handled();
                                    }),
                                    FSlateColor(PanelBg), FSlateColor(AccentCyanBorder), 156.0f, 44.0f, 17)
                            ]
                        ]
                    ]
                ]

                // 太阳系常驻「八大行星」快捷直达条（仅在太阳系巡航关卡显示，纯净模式自动隐藏）
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(0, 8, 0, 0)
                [
                    SNew(SHorizontalBox)
                    .Visibility(this, &SArkVoyageHUDWidget::GetSolarRibbonVisibility)
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildSolarRibbonPill(EArkSolarBody::S00_Overview, TEXT("全景"), 62.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildSolarRibbonPill(EArkSolarBody::S01_Sun, TEXT("太阳"), 62.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildSolarRibbonPill(EArkSolarBody::S02_Mercury, TEXT("水星"), 62.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildSolarRibbonPill(EArkSolarBody::S03_Venus, TEXT("金星"), 62.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildSolarRibbonPill(EArkSolarBody::S04_Earth, TEXT("地球"), 62.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildSolarRibbonPill(EArkSolarBody::S06_Mars, TEXT("火星"), 62.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildSolarRibbonPill(EArkSolarBody::S07_Jupiter, TEXT("木星"), 62.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildSolarRibbonPill(EArkSolarBody::S10_Saturn, TEXT("土星"), 62.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildSolarRibbonPill(EArkSolarBody::S11_Uranus, TEXT("天王星"), 74.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildSolarRibbonPill(EArkSolarBody::S12_Neptune, TEXT("海王星"), 74.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [
                        BuildActionButton(FText::FromString(TEXT("◀")),
                            FOnClicked::CreateLambda([this]() {
                                if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->StepSolarBody(-1);
                                return FReply::Handled();
                            }), FSlateColor(PanelBg), FSlateColor(AccentCyanBorder), 44.0f, 38.0f, 15)
                    ]
                    + SHorizontalBox::Slot().AutoWidth()
                    [
                        BuildActionButton(FText::FromString(TEXT("▶")),
                            FOnClicked::CreateLambda([this]() {
                                if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->StepSolarBody(1);
                                return FReply::Handled();
                            }), FSlateColor(PanelBg), FSlateColor(AccentCyanBorder), 44.0f, 38.0f, 15)
                    ]
                ]

                // 银河系常驻「12 奇观」快捷直达条（仅在银河系巡航关卡显示，纯净模式自动隐藏）
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(0, 8, 0, 0)
                [
                    SNew(SHorizontalBox)
                    .Visibility(this, &SArkVoyageHUDWidget::GetGalacticRibbonVisibility)
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G01_Proxima, TEXT("比邻星"), 58.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G02_Sirius, TEXT("天狼双星"), 68.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G03_Pleiades, TEXT("昴星团"), 58.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G04_OrionM42, TEXT("猎户"), 48.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G05_CrabM1, TEXT("蟹状"), 48.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G06_RingM57, TEXT("环状"), 48.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G07_M13, TEXT("M13"), 46.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G08_Pillars, TEXT("创生柱"), 58.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G09_Horsehead, TEXT("马头"), 48.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G10_Homunculus, TEXT("人像"), 48.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G11_HLTau, TEXT("金牛HL"), 62.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [ BuildGalacticRibbonPill(EArkGalacticBody::G12_SgrA, TEXT("人马A*"), 62.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 4, 0)
                    [
                        BuildActionButton(FText::FromString(TEXT("◀")),
                            FOnClicked::CreateLambda([this]() {
                                if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->StepGalacticBody(-1);
                                return FReply::Handled();
                            }), FSlateColor(PanelBg), FSlateColor(AccentCyanBorder), 40.0f, 38.0f, 15)
                    ]
                    + SHorizontalBox::Slot().AutoWidth()
                    [
                        BuildActionButton(FText::FromString(TEXT("▶")),
                            FOnClicked::CreateLambda([this]() {
                                if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->StepGalacticBody(1);
                                return FReply::Handled();
                            }), FSlateColor(PanelBg), FSlateColor(AccentCyanBorder), 40.0f, 38.0f, 15)
                    ]
                ]

                // 河外星系常驻「8 大星系」快捷直达条（可通过顶部「天体栏」一键收放）
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(0, 8, 0, 0)
                [
                    SNew(SHorizontalBox)
                    .Visibility(this, &SArkVoyageHUDWidget::GetExtragalacticRibbonVisibility)
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildExtragalacticRibbonPill(EArkExtragalacticBody::X01_Andromeda, TEXT("仙女座"), 68.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildExtragalacticRibbonPill(EArkExtragalacticBody::X02_Whirlpool, TEXT("涡状M51"), 72.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildExtragalacticRibbonPill(EArkExtragalacticBody::X03_Needle, TEXT("针状"), 56.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildExtragalacticRibbonPill(EArkExtragalacticBody::X04_CigarM82, TEXT("雪茄M82"), 72.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildExtragalacticRibbonPill(EArkExtragalacticBody::X05_LMC, TEXT("大麦云"), 68.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildExtragalacticRibbonPill(EArkExtragalacticBody::X06_Antennae, TEXT("触须"), 56.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildExtragalacticRibbonPill(EArkExtragalacticBody::X07_CentaurusA, TEXT("半人马A"), 74.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [ BuildExtragalacticRibbonPill(EArkExtragalacticBody::X09_SMACS0723, TEXT("SMACS"), 70.0f) ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                    [
                        BuildActionButton(FText::FromString(TEXT("◀")),
                            FOnClicked::CreateLambda([this]() {
                                if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->StepExtragalacticBody(-1);
                                return FReply::Handled();
                            }), FSlateColor(PanelBg), FSlateColor(AccentCyanBorder), 42.0f, 38.0f, 15)
                    ]
                    + SHorizontalBox::Slot().AutoWidth()
                    [
                        BuildActionButton(FText::FromString(TEXT("▶")),
                            FOnClicked::CreateLambda([this]() {
                                if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->StepExtragalacticBody(1);
                                return FReply::Handled();
                            }), FSlateColor(PanelBg), FSlateColor(AccentCyanBorder), 42.0f, 38.0f, 15)
                    ]
                ]

                // 中部透传区 + 展开抽屉（星图导航 / 设置 / 星碑）
                + SVerticalBox::Slot().FillHeight(1.0f)
                [
                    SNew(SHorizontalBox)
                    .Visibility(EVisibility::SelfHitTestInvisible)

                    // 左侧展开「星图导航」双栏无裁切抽屉：左栏太阳系全景+八大行星+卫星全显，右栏 M1 五大解谜课题
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(0, 8, 0, 0)
                    [
                        SNew(SBorder)
                        .Visibility(this, &SArkVoyageHUDWidget::GetStarMapDrawerVisibility)
                        .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                        .BorderBackgroundColor(AccentCyanBorder)
                        .Padding(FMargin(1.5f))
                        [
                            SNew(SBorder)
                            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                            .BorderBackgroundColor(FLinearColor(0.025f, 0.048f, 0.092f, 0.96f))
                            .Padding(FMargin(10.0f))
                            [
                                SNew(SHorizontalBox)

                                // 左栏：太阳系(16) / 银河系(12) / 河外星系(8) 三标签切换，零滚动一屏全显
                                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)
                                [
                                    SNew(SVerticalBox)
                                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
                                    [
                                        SNew(SHorizontalBox)
                                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                                        [
                                            BuildActionButton(FText::FromString(TEXT("★ 太阳系 · 16")),
                                                FOnClicked::CreateLambda([this]() { StarMapTabIndex = 0; return FReply::Handled(); }),
                                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(StarMapTabIndex == 0 ? AccentAmber : PanelBg); }),
                                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(StarMapTabIndex == 0 ? AccentAmberBorder : PanelBorder); }),
                                                166.0f, 34.0f, 14)
                                        ]
                                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                                        [
                                            BuildActionButton(FText::FromString(TEXT("✦ 银河系 · 12")),
                                                FOnClicked::CreateLambda([this]() { StarMapTabIndex = 1; return FReply::Handled(); }),
                                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(StarMapTabIndex == 1 ? AccentCyan : PanelBg); }),
                                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(StarMapTabIndex == 1 ? AccentCyanBorder : PanelBorder); }),
                                                166.0f, 34.0f, 14)
                                        ]
                                        + SHorizontalBox::Slot().AutoWidth()
                                        [
                                            BuildActionButton(FText::FromString(TEXT("◈ 河外星系 · 8")),
                                                FOnClicked::CreateLambda([this]() { StarMapTabIndex = 2; return FReply::Handled(); }),
                                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(StarMapTabIndex == 2 ? FLinearColor(0.46f, 0.28f, 0.72f, 0.94f) : PanelBg); }),
                                                TAttribute<FSlateColor>::CreateLambda([this]() { return FSlateColor(StarMapTabIndex == 2 ? FLinearColor(0.82f, 0.66f, 1.0f, 0.92f) : PanelBorder); }),
                                                166.0f, 34.0f, 14)
                                        ]
                                    ]
                                    + SVerticalBox::Slot().AutoHeight()
                                    [ SolarPanel ]
                                    + SVerticalBox::Slot().AutoHeight()
                                    [ GalacticPanel ]
                                    + SVerticalBox::Slot().AutoHeight()
                                    [ ExtragalacticPanel ]
                                ]

                                // 中间细青色分隔线
                                + SHorizontalBox::Slot().AutoWidth().Padding(10, 2, 10, 2)
                                [
                                    SNew(SBox).WidthOverride(1.5f)
                                    [
                                        SNew(SBorder)
                                        .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                                        .BorderBackgroundColor(FLinearColor(0.32f, 0.62f, 0.84f, 0.45f))
                                    ]
                                ]

                                // 右栏仅显示玩家可完成的勘察课题。
                                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)
                                [
                                    SNew(SVerticalBox)
                                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)
                                    [
                                        SNew(STextBlock)
                                        .Text(FText::FromString(TEXT("勘察解谜")))
                                        .Font(MakeArkFont(14, true))
                                        .ColorAndOpacity(FLinearColor(1.0f, 0.80f, 0.38f, 1.0f))
                                    ]
                                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)
                                    [
                                        SNew(SHorizontalBox)
                                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                                        [ BuildStarMapMissionButton(EArkSectorKind::LunarRidge_E06, TEXT("P1 月面视差"), 120.0f) ]
                                        + SHorizontalBox::Slot().AutoWidth()
                                        [ BuildStarMapMissionButton(EArkSectorKind::SaturnIce_K09, TEXT("P2 土星裂冰"), 120.0f) ]
                                    ]
                                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)
                                    [
                                        SNew(SHorizontalBox)
                                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                                        [ BuildStarMapMissionButton(EArkSectorKind::TitanRadar_S15, TEXT("P3 土卫六"), 120.0f) ]
                                        + SHorizontalBox::Slot().AutoWidth()
                                        [ BuildStarMapMissionButton(EArkSectorKind::OrionRelay_G04, TEXT("P4 猎户布网"), 120.0f) ]
                                    ]
                                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)
                                    [
                                        SNew(SHorizontalBox)
                                        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                                        [
                                            BuildActionButton(
                                                TAttribute<FText>::CreateLambda([this]() {
                                                    bool bDone = false;
                                                    if (AArkVoyagePlayerController* PC = OwnerController.Get())
                                                        if (UGameInstance* GI = PC->GetGameInstance())
                                                            if (UArkSurveySubsystem* S = GI->GetSubsystem<UArkSurveySubsystem>())
                                                                bDone = S->IsG02BaselineCompleted();
                                                    return FText::FromString(bDone ? TEXT("✓ P4 天狼双基线") : TEXT("P4 天狼双基线"));
                                                }),
                                                FOnClicked::CreateLambda([this]() {
                                                    if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->WarpToGalacticBody(EArkGalacticBody::G02_Sirius);
                                                    return FReply::Handled();
                                                }),
                                                TAttribute<FSlateColor>::CreateLambda([this]() -> FSlateColor {
                                                    if (AArkVoyagePlayerController* PC = OwnerController.Get())
                                                    {
                                                        if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                                                            if (Pawn->GetTelemetry().Sector == EArkSectorKind::Galactic_Cruise && Pawn->GetActiveGalacticBody() == EArkGalacticBody::G02_Sirius)
                                                                return FSlateColor(AccentAmber);
                                                        if (UGameInstance* GI = PC->GetGameInstance())
                                                            if (UArkSurveySubsystem* S = GI->GetSubsystem<UArkSurveySubsystem>())
                                                                if (S->IsG02BaselineCompleted()) return FSlateColor(ShutterReady);
                                                    }
                                                    return FSlateColor(PanelBg);
                                                }),
                                                FSlateColor(PanelBorder), 120.0f, 40.0f, 13)
                                        ]
                                        + SHorizontalBox::Slot().AutoWidth()
                                        [ BuildStarMapMissionButton(EArkSectorKind::Lensing_X09, TEXT("P5 引力透镜"), 120.0f) ]
                                    ]
                                ]
                            ]
                        ]
                    ]

                    + SHorizontalBox::Slot().FillWidth(1.0f)
                    [ SNew(SSpacer).Visibility(EVisibility::SelfHitTestInvisible) ]

                    // 右侧「设置 / 光学」展开抽屉
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(0, 10, 0, 0)
                    [
                        SNew(SBorder)
                        .Visibility(this, &SArkVoyageHUDWidget::GetOpticsDrawerVisibility)
                        .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                        .BorderBackgroundColor(PanelBorder)
                        .Padding(FMargin(1.5f))
                        [
                            SNew(SBorder)
                            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                            .BorderBackgroundColor(FLinearColor(0.03f, 0.055f, 0.10f, 0.92f))
                            .Padding(FMargin(12.0f))
                            [
                                SNew(SVerticalBox)

                                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
                                [
                                    SNew(SHorizontalBox)
                                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                                    [
                                        BuildActionButton(FText::FromString(TEXT("拉远 −")),
                                            FOnClicked::CreateLambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->AdjustZoomStep(-1.0f);
                                                return FReply::Handled();
                                            }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 88.0f, 46.0f, 16)
                                    ]
                                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(4, 0, 10, 0)
                                    [ SNew(STextBlock).Text(this, &SArkVoyageHUDWidget::GetZoomLabel).Font(MakeArkFont(16, true)).ColorAndOpacity(TextPrimary) ]
                                    + SHorizontalBox::Slot().AutoWidth()
                                    [
                                        BuildActionButton(FText::FromString(TEXT("放大 +")),
                                            FOnClicked::CreateLambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->AdjustZoomStep(1.0f);
                                                return FReply::Handled();
                                            }), FSlateColor(AccentAmber), FSlateColor(AccentAmberBorder), 88.0f, 46.0f, 16)
                                    ]
                                ]

                                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
                                [
                                    SNew(SHorizontalBox)
                                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
                                    [
                                        BuildActionButton(TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetFocalLabel),
                                            FOnClicked::CreateLambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->CycleFocalLength();
                                                return FReply::Handled();
                                            }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 110.0f, 46.0f, 16)
                                    ]
                                    + SHorizontalBox::Slot().AutoWidth()
                                    [
                                        BuildActionButton(TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetWavebandLabel),
                                            FOnClicked::CreateLambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->CycleWaveband();
                                                return FReply::Handled();
                                            }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 120.0f, 46.0f, 16)
                                    ]
                                ]

                                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
                                [
                                    SNew(SHorizontalBox)
                                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                                    [
                                        BuildActionButton(FText::FromString(TEXT("暗 EV−")),
                                            FOnClicked::CreateLambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->AdjustExposureEV(-0.3f);
                                                return FReply::Handled();
                                            }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 78.0f, 46.0f, 15)
                                    ]
                                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                                    [
                                        BuildActionButton(FText::FromString(TEXT("亮 EV+")),
                                            FOnClicked::CreateLambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->AdjustExposureEV(0.3f);
                                                return FReply::Handled();
                                            }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 78.0f, 46.0f, 15)
                                    ]
                                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                                    [
                                        BuildActionButton(TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetProbeLightLabel),
                                            FOnClicked::CreateLambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->ToggleProbeLight();
                                                return FReply::Handled();
                                            }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 74.0f, 46.0f, 15)
                                    ]
                                    + SHorizontalBox::Slot().AutoWidth()
                                    [
                                        BuildActionButton(FText::FromString(TEXT("重置")),
                                            FOnClicked::CreateLambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->ResetToSectorDefault();
                                                ClosePanel(false);
                                                return FReply::Handled();
                                            }), FSlateColor(BrakeRed), FSlateColor(BrakeBorder), 72.0f, 46.0f, 16)
                                    ]
                                ]

                                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
                                [
                                    SNew(SHorizontalBox)
                                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
                                    [
                                        BuildActionButton(TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetStarfieldLabel),
                                            FOnClicked::CreateLambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->CycleStarfieldBrightness();
                                                return FReply::Handled();
                                            }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 154.0f, 44.0f, 15)
                                    ]
                                    + SHorizontalBox::Slot().AutoWidth()
                                    [
                                        BuildActionButton(TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetHabitatLightLabel),
                                            FOnClicked::CreateLambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->CycleHabitatLightIntensity();
                                                return FReply::Handled();
                                            }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 154.0f, 44.0f, 15)
                                    ]
                                ]

                                + SVerticalBox::Slot().AutoHeight()
                                [
                                    BuildActionButton(
                                        TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetResolutionLabel),
                                        FOnClicked::CreateLambda([this]() {
                                            if (auto* PC = OwnerController.Get())
                                                if (UGameInstance* GI = PC->GetGameInstance())
                                                    if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                                                    {
                                                        Survey->CycleResolutionPreset();
                                                        if (auto* Pawn = PC->GetArkPawn())
                                                            Pawn->ShowHudToast(FString::Printf(TEXT("渲染分辨率已切换：%s"), *Survey->GetResolutionDisplayLabel()), true, 2.6f);
                                                    }
                                            return FReply::Handled();
                                        }),
                                        TAttribute<FSlateColor>::CreateLambda([this]() {
                                            if (auto* PC = OwnerController.Get())
                                                if (UGameInstance* GI = PC->GetGameInstance())
                                                    if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                                                        if (Survey->GetResolutionPreset() == EArkResolutionPreset::Native100)
                                                            return FSlateColor(AccentCyan);
                                            return FSlateColor(PanelBg);
                                        }),
                                        FSlateColor(AccentCyanBorder), 316.0f, 48.0f, 15)
                                ]
                            ]
                        ]
                    ]

                    // 星碑归档抽屉
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(0, 10, 0, 0)
                    [
                        SNew(SBorder)
                        .Visibility(this, &SArkVoyageHUDWidget::GetArchiveDrawerVisibility)
                        .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                        .BorderBackgroundColor(PanelBorder)
                        .Padding(FMargin(1.5f))
                        [
                            SNew(SBorder)
                            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                            .BorderBackgroundColor(FLinearColor(0.03f, 0.055f, 0.10f, 0.94f))
                            .Padding(FMargin(12.0f))
                            [
                                SNew(SBox).WidthOverride(340.0f).MaxDesiredHeight(240.0f)
                                [
                                    SNew(SVerticalBox)
                                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
                                    [
                                        SNew(STextBlock)
                                        .Text(FText::FromString(TEXT("方舟星碑 · 点击「复拍」还原当时机位")))
                                        .Font(MakeArkFont(15, true))
                                        .ColorAndOpacity(FLinearColor(1.0f, 0.78f, 0.36f, 1.0f))
                                    ]
                                    + SVerticalBox::Slot().FillHeight(1.0f)
                                    [
                                        SNew(SScrollBox)
                                        + SScrollBox::Slot()
                                        [ SAssignNew(ArchiveListBox, SVerticalBox) ]
                                    ]
                                ]
                            ]
                        ]
                    ]
                ]

                // 底部主控区（正常模式下可通过顶部「收起 ▾ / 操控 ▴」自由折叠展开）
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(SHorizontalBox)
                    .Visibility(this, &SArkVoyageHUDWidget::GetBottomControlsVisibility)

                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom)
                    [
                        SNew(SBox).Visibility(this, &SArkVoyageHUDWidget::GetMoveStickVisibility)
                        [ SNew(SArkVirtualStick).Controller(OwnerController) ]
                    ]

                    + SHorizontalBox::Slot().FillWidth(1.0f).HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(12.0f, 0.0f, 12.0f, 4.0f)
                    [
                        SNew(SBorder)
                        .Visibility(EVisibility::SelfHitTestInvisible)
                        .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                        .BorderBackgroundColor(FLinearColor(0.035f, 0.058f, 0.105f, 0.80f))
                        .Padding(FMargin(14.0f, 9.0f))
                        [
                            SNew(STextBlock)
                            .Text(this, &SArkVoyageHUDWidget::GetObjectiveText)
                            .Font(MakeArkFont(15, true))
                            .WrapTextAt(390.0f)
                            .ColorAndOpacity(TextPrimary)
                        ]
                    ]

                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom)
                    [
                        SNew(SVerticalBox)

                        // P3 土卫六专属：波段切换 + 曝光微调直达键
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 0, 0, 8)
                        [
                            SNew(SHorizontalBox)
                            .Visibility(this, &SArkVoyageHUDWidget::GetS15QuickControlsVisibility)
                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
                            [
                                BuildActionButton(TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetWavebandLabel),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->CycleWaveband();
                                        return FReply::Handled();
                                    }), FSlateColor(AccentCyan), FSlateColor(AccentCyanBorder), 124.0f, 48.0f, 16)
                            ]
                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
                            [
                                BuildActionButton(FText::FromString(TEXT("EV −")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->AdjustExposureEV(-0.3f);
                                        return FReply::Handled();
                                    }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 70.0f, 48.0f, 16)
                            ]
                            + SHorizontalBox::Slot().AutoWidth()
                            [
                                BuildActionButton(FText::FromString(TEXT("EV +")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->AdjustExposureEV(0.3f);
                                        return FReply::Handled();
                                    }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 70.0f, 48.0f, 16)
                            ]
                        ]

                        // P4-B G02 天狼双星专属：压低曝光分离白矮星 B + 双基线测站采样与清除
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 0, 0, 8)
                        [
                            SNew(SHorizontalBox)
                            .Visibility(this, &SArkVoyageHUDWidget::GetG02QuickControlsVisibility)
                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                            [
                                BuildActionButton(FText::FromString(TEXT("EV −")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->AdjustExposureEV(-0.35f);
                                        return FReply::Handled();
                                    }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 64.0f, 48.0f, 15)
                            ]
                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                            [
                                BuildActionButton(FText::FromString(TEXT("EV +")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->AdjustExposureEV(0.35f);
                                        return FReply::Handled();
                                    }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 64.0f, 48.0f, 15)
                            ]
                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                            [
                                BuildActionButton(TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetG02BaselineLabel),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->RecordG02BaselineStation();
                                        return FReply::Handled();
                                    }), FSlateColor(AccentCyan), FSlateColor(AccentCyanBorder), 146.0f, 48.0f, 16)
                            ]
                            + SHorizontalBox::Slot().AutoWidth()
                            [
                                BuildActionButton(FText::FromString(TEXT("清除")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->ClearG02BaselineStations();
                                        return FReply::Handled();
                                    }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 64.0f, 48.0f, 15)
                            ]
                        ]

                        // P4 猎户座专属：投放中继航标 + 撤销键
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 0, 0, 8)
                        [
                            SNew(SHorizontalBox)
                            .Visibility(this, &SArkVoyageHUDWidget::GetG04QuickControlsVisibility)
                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
                            [
                                BuildActionButton(TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetG04DeployLabel),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->DeployG04RelayBeacon();
                                        return FReply::Handled();
                                    }), FSlateColor(AccentCyan), FSlateColor(AccentCyanBorder), 156.0f, 50.0f, 17)
                            ]
                            + SHorizontalBox::Slot().AutoWidth()
                            [
                                BuildActionButton(FText::FromString(TEXT("撤销")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->UndoG04RelayBeacon();
                                        return FReply::Handled();
                                    }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 78.0f, 50.0f, 16)
                            ]
                        ]

                        // P5 引力透镜专属：锁定当前弧像 + 清除重选
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 0, 0, 8)
                        [
                            SNew(SHorizontalBox)
                            .Visibility(this, &SArkVoyageHUDWidget::GetX09QuickControlsVisibility)
                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
                            [
                                BuildActionButton(TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetX09LockArcLabel),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->SelectAimedX09Arc();
                                        return FReply::Handled();
                                    }), FSlateColor(AccentCyan), FSlateColor(AccentCyanBorder), 146.0f, 50.0f, 17)
                            ]
                            + SHorizontalBox::Slot().AutoWidth()
                            [
                                BuildActionButton(FText::FromString(TEXT("重选")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->ClearX09ArcSelection();
                                        return FReply::Handled();
                                    }), FSlateColor(PanelBg), FSlateColor(PanelBorder), 78.0f, 50.0f, 16)
                            ]
                        ]

                        // S01 太阳专属：源工程三波段忠实切换（AIA 171Å 热日冕 / HMI 光球黑子 / AIA 304Å 色球日珥）
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 0, 0, 8)
                        [
                            SNew(SHorizontalBox)
                            .Visibility(this, &SArkVoyageHUDWidget::GetS01SunBandVisibility)
                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                            [
                                BuildActionButton(FText::FromString(TEXT("171Å 日冕")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->SetSunBand(0);
                                        return FReply::Handled();
                                    }),
                                    TAttribute<FSlateColor>::CreateLambda([this]() -> FSlateColor {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn())
                                            if (Pawn->GetSunBand() == 0) return FSlateColor(AccentAmber);
                                        return FSlateColor(PanelBg);
                                    }), FSlateColor(AccentAmberBorder), 96.0f, 44.0f, 15)
                            ]
                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                            [
                                BuildActionButton(FText::FromString(TEXT("HMI 光球")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->SetSunBand(1);
                                        return FReply::Handled();
                                    }),
                                    TAttribute<FSlateColor>::CreateLambda([this]() -> FSlateColor {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn())
                                            if (Pawn->GetSunBand() == 1) return FSlateColor(AccentAmber);
                                        return FSlateColor(PanelBg);
                                    }), FSlateColor(PanelBorder), 92.0f, 44.0f, 15)
                            ]
                            + SHorizontalBox::Slot().AutoWidth()
                            [
                                BuildActionButton(FText::FromString(TEXT("304Å 色球")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->SetSunBand(2);
                                        return FReply::Handled();
                                    }),
                                    TAttribute<FSlateColor>::CreateLambda([this]() -> FSlateColor {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn())
                                            if (Pawn->GetSunBand() == 2) return FSlateColor(AccentAmber);
                                        return FSlateColor(PanelBg);
                                    }), FSlateColor(PanelBorder), 96.0f, 44.0f, 15)
                            ]
                        ]

                        // 无限缩放控制栏（长按连续平滑无极拉近/拉远，点按微步缩放）+ 一键还原初始视角！
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 0, 0, 8)
                        [
                            SNew(SHorizontalBox)
                            .Visibility(this, &SArkVoyageHUDWidget::GetZoomQuickBarVisibility)
                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                            [
                                SNew(SBox).MinDesiredWidth(84.0f).MinDesiredHeight(46.0f)
                                [
                                    SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(PanelBorder).Padding(FMargin(1.5f))
                                    [
                                        SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(PanelBg).HAlign(HAlign_Center).VAlign(VAlign_Center)
                                        [
                                            SNew(SButton).ButtonStyle(FCoreStyle::Get(), "NoBorder").ContentPadding(FMargin(10, 8))
                                            .OnPressed_Lambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn())
                                                {
                                                    Pawn->AdjustZoomStep(-0.42f);
                                                    Pawn->SetContinuousZoomInput(-1.0f);
                                                }
                                            })
                                            .OnReleased_Lambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->SetContinuousZoomInput(0.0f);
                                            })
                                            [ SNew(STextBlock).Text(FText::FromString(TEXT("缩小 −"))).Font(MakeArkFont(16)).ColorAndOpacity(TextPrimary) ]
                                        ]
                                    ]
                                ]
                            ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(2, 0, 6, 0)
                            [
                                SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                                .BorderBackgroundColor(FLinearColor(0.04f, 0.07f, 0.13f, 0.86f)).Padding(FMargin(9.0f, 8.0f))
                                [ SNew(STextBlock).Text(this, &SArkVoyageHUDWidget::GetZoomLabel).Font(MakeArkFont(14, true)).ColorAndOpacity(TextPrimary) ]
                            ]
                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
                            [
                                SNew(SBox).MinDesiredWidth(84.0f).MinDesiredHeight(46.0f)
                                [
                                    SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(AccentCyanBorder).Padding(FMargin(1.5f))
                                    [
                                        SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(PanelBg).HAlign(HAlign_Center).VAlign(VAlign_Center)
                                        [
                                            SNew(SButton).ButtonStyle(FCoreStyle::Get(), "NoBorder").ContentPadding(FMargin(10, 8))
                                            .OnPressed_Lambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn())
                                                {
                                                    Pawn->AdjustZoomStep(0.42f);
                                                    Pawn->SetContinuousZoomInput(1.0f);
                                                }
                                            })
                                            .OnReleased_Lambda([this]() {
                                                if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->SetContinuousZoomInput(0.0f);
                                            })
                                            [ SNew(STextBlock).Text(FText::FromString(TEXT("放大 ＋"))).Font(MakeArkFont(16)).ColorAndOpacity(TextPrimary) ]
                                        ]
                                    ]
                                ]
                            ]
                            + SHorizontalBox::Slot().AutoWidth()
                            [
                                BuildActionButton(FText::FromString(TEXT("一键还原")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->ResetActiveViewToInitial();
                                        return FReply::Handled();
                                    }), FSlateColor(FLinearColor(0.14f, 0.28f, 0.44f, 0.92f)), FSlateColor(AccentAmberBorder), 96.0f, 46.0f, 15)
                            ]
                        ]

                        // 常规飞行高度微调 + 急刹
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 0, 0, 8)
                        [
                            SNew(SHorizontalBox)
                            .Visibility(this, &SArkVoyageHUDWidget::GetAltitudeVisibility)

                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
                            [
                                SNew(SBox).MinDesiredWidth(84.0f).MinDesiredHeight(48.0f)
                                [
                                    SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(PanelBorder).Padding(FMargin(1.5f))
                                    [
                                        SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(PanelBg).HAlign(HAlign_Center).VAlign(VAlign_Center)
                                        [
                                            SNew(SButton).ButtonStyle(FCoreStyle::Get(), "NoBorder").ContentPadding(FMargin(12, 10))
                                            .OnPressed_Lambda([this]() { if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->SetAltitudeInput(1.0f); })
                                            .OnReleased_Lambda([this]() { if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->SetAltitudeInput(0.0f); })
                                            [ SNew(STextBlock).Text(FText::FromString(TEXT("上升 ▲"))).Font(MakeArkFont(16)).ColorAndOpacity(TextPrimary) ]
                                        ]
                                    ]
                                ]
                            ]

                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
                            [
                                SNew(SBox).MinDesiredWidth(84.0f).MinDesiredHeight(48.0f)
                                [
                                    SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(PanelBorder).Padding(FMargin(1.5f))
                                    [
                                        SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(PanelBg).HAlign(HAlign_Center).VAlign(VAlign_Center)
                                        [
                                            SNew(SButton).ButtonStyle(FCoreStyle::Get(), "NoBorder").ContentPadding(FMargin(12, 10))
                                            .OnPressed_Lambda([this]() { if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->SetAltitudeInput(-1.0f); })
                                            .OnReleased_Lambda([this]() { if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->SetAltitudeInput(0.0f); })
                                            [ SNew(STextBlock).Text(FText::FromString(TEXT("下降 ▼"))).Font(MakeArkFont(16)).ColorAndOpacity(TextPrimary) ]
                                        ]
                                    ]
                                ]
                            ]

                            + SHorizontalBox::Slot().AutoWidth()
                            [
                                BuildActionButton(FText::FromString(TEXT("急刹")),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->TriggerEmergencyBrake();
                                        return FReply::Handled();
                                    }), FSlateColor(BrakeRed), FSlateColor(BrakeBorder), 76.0f, 48.0f, 16)
                            ]
                        ]

                        // 下排：锁定星舰/自由视角 + 拍照/拍摄取证
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)
                        [
                            SNew(SHorizontalBox)

                            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 10, 0)
                            [
                                SNew(SBox).Visibility(this, &SArkVoyageHUDWidget::GetLockButtonVisibility)
                                [
                                    BuildActionButton(
                                        TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetLockLabel),
                                        FOnClicked::CreateLambda([this]() {
                                            if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->ToggleCameraMode();
                                            return FReply::Handled();
                                        }),
                                        TAttribute<FSlateColor>::CreateSP(this, &SArkVoyageHUDWidget::GetLockBgColor),
                                        FSlateColor(AccentCyanBorder), 124.0f, 54.0f, 18)
                                ]
                            ]

                            + SHorizontalBox::Slot().AutoWidth()
                            [
                                BuildActionButton(
                                    TAttribute<FText>::CreateSP(this, &SArkVoyageHUDWidget::GetShutterLabel),
                                    FOnClicked::CreateLambda([this]() {
                                        if (auto* PC = OwnerController.Get()) if (auto* Pawn = PC->GetArkPawn()) Pawn->CaptureShutterPhoto();
                                        return FReply::Handled();
                                    }),
                                    TAttribute<FSlateColor>::CreateSP(this, &SArkVoyageHUDWidget::GetShutterBgColor),
                                    FSlateColor(AccentAmberBorder), 126.0f, 54.0f, 18)
                            ]
                        ]
                    ]
                ]
            ]
        ]
    ];
}

void SArkVoyageHUDWidget::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
    SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
    if (bArchiveDrawerOpen)
    {
        if (AArkVoyagePlayerController* PC = OwnerController.Get())
            if (UGameInstance* GI = PC->GetGameInstance())
                if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                    if (Survey->GetArchive().Num() != LastArchiveCount) RebuildArchiveList();
    }
}

void SArkVoyageHUDWidget::SetStarMapDrawerOpen(bool bOpen)
{
    if (bOpen || bStarMapDrawerOpen) SetPanel(bOpen ? EPanel::StarMap : EPanel::None);
}

bool SArkVoyageHUDWidget::HasOpenPanel() const
{
    return bStarMapDrawerOpen || bOpticsDrawerOpen || bArchiveDrawerOpen;
}

void SArkVoyageHUDWidget::SetPanel(EPanel Panel)
{
    if (Panel == EPanel::None)
    {
        ClosePanel(true);
        return;
    }
    if (!HasOpenPanel())
    {
        AArkVoyagePlayerController* PC = OwnerController.Get();
        AArkCameraPawn* Pawn = PC ? PC->GetArkPawn() : nullptr;
        bResumeAfterPanel = Pawn && Pawn->IsLocalTourCruising();
        if (PC) PC->ClearDrivingInput();
        if (Pawn) Pawn->SuspendLocalTour();
    }
    bStarMapDrawerOpen = Panel == EPanel::StarMap;
    bOpticsDrawerOpen = Panel == EPanel::Optics;
    bArchiveDrawerOpen = Panel == EPanel::Archive;
    if (bArchiveDrawerOpen) RebuildArchiveList();
}

void SArkVoyageHUDWidget::ClosePanel(bool bResumeCruise)
{
    const bool bResume = HasOpenPanel() && bResumeCruise && bResumeAfterPanel;
    bStarMapDrawerOpen = false;
    bOpticsDrawerOpen = false;
    bArchiveDrawerOpen = false;
    bResumeAfterPanel = false;
    if (bResume)
    {
        if (auto* PC = OwnerController.Get())
            if (auto* Pawn = PC->GetArkPawn(); Pawn && Pawn->HasLocalTour() && !Pawn->IsLocalTourCruising())
                Pawn->ActivateTourAction();
    }
}

void SArkVoyageHUDWidget::SetFullscreenMode(bool bFullscreen)
{
    if (bCleanPhotoMode == bFullscreen) return;
    bCleanPhotoMode = bFullscreen;
    if (bFullscreen)
    {
        ClosePanel(true);
        if (AArkVoyagePlayerController* PC = OwnerController.Get())
        {
            PC->ClearDrivingInput();
            if (AArkCameraPawn* Pawn = PC->GetArkPawn())
            {
                if (!Pawn->IsLocalTourCruising()) Pawn->SuspendLocalTour();
                Pawn->ShowHudToast(TEXT("双击屏幕或按返回键恢复界面"), true, 2.0f);
            }
        }
    }
    else
    {
        if (AArkVoyagePlayerController* PC = OwnerController.Get())
            if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                Pawn->ShowHudToast(TEXT("✓ 已恢复界面"), true, 1.5f);
    }
}

void SArkVoyageHUDWidget::SetHudCollapsed(bool bCollapseRibbon, bool bCollapseControls)
{
    bRibbonExpanded = !bCollapseRibbon;
    bControlsExpanded = !bCollapseControls;
}

TSharedRef<SWidget> SArkVoyageHUDWidget::BuildSectorPill(EArkSectorKind Sector, const FString& Label, float Width)
{
    return BuildActionButton(
        FText::FromString(Label),
        FOnClicked::CreateLambda([this, Sector]() {
            if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->SwitchToSector(Sector);
            return FReply::Handled();
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Sector]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == Sector) return FSlateColor(AccentAmber);
            return FSlateColor(PanelBg);
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Sector]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == Sector) return FSlateColor(AccentAmberBorder);
            return FSlateColor(PanelBorder);
        }),
        Width, 44.0f, 15);
}

TSharedRef<SWidget> SArkVoyageHUDWidget::BuildStarMapMissionButton(EArkSectorKind Sector, const FString& Label, float Width)
{
    return BuildActionButton(
        TAttribute<FText>::CreateLambda([this, Sector, Label]() {
            bool bDone = false;
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (UGameInstance* GI = PC->GetGameInstance())
                    if (UArkSurveySubsystem* S = GI->GetSubsystem<UArkSurveySubsystem>())
                        bDone = S->IsSectorCompleted(Sector);
            return FText::FromString(bDone ? (TEXT("✓ ") + Label) : Label);
        }),
        FOnClicked::CreateLambda([this, Sector]() {
            if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->SwitchToSector(Sector);
            return FReply::Handled();
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Sector]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
            {
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == Sector) return FSlateColor(AccentAmber);
                if (UGameInstance* GI = PC->GetGameInstance())
                    if (UArkSurveySubsystem* S = GI->GetSubsystem<UArkSurveySubsystem>())
                        if (S->IsSectorCompleted(Sector)) return FSlateColor(ShutterReady);
            }
            return FSlateColor(PanelBg);
        }),
        FSlateColor(PanelBorder), Width, 44.0f, 14);
}

TSharedRef<SWidget> SArkVoyageHUDWidget::BuildSolarBodyButton(
    EArkSolarBody Body, const FString& CustomLabel, float Width, float Height, int32 FontSize)
{
    const FString BaseLabel = CustomLabel.IsEmpty()
        ? FString::Printf(TEXT("%s %s"),
            *UArkSurveySubsystem::GetSolarBodyCode(Body),
            *UArkSurveySubsystem::GetSolarBodyName(Body))
        : CustomLabel;
    return BuildActionButton(
        TAttribute<FText>::CreateLambda([this, Body, BaseLabel]() {
            bool bDone = false;
            if (Body != EArkSolarBody::S00_Overview)
                if (AArkVoyagePlayerController* PC = OwnerController.Get())
                    if (UGameInstance* GI = PC->GetGameInstance())
                        if (UArkSurveySubsystem* S = GI->GetSubsystem<UArkSurveySubsystem>())
                            bDone = S->IsSolarBodyPhotographed(Body);
            return FText::FromString(bDone ? (TEXT("✓") + BaseLabel) : BaseLabel);
        }),
        FOnClicked::CreateLambda([this, Body]() {
            if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->WarpToSolarBody(Body);
            return FReply::Handled();
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
            {
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::SolarSystem_Cruise && Pawn->GetActiveSolarBody() == Body)
                        return FSlateColor(Body == EArkSolarBody::S00_Overview ? AccentAmber : AccentCyan);
                if (Body != EArkSolarBody::S00_Overview)
                    if (UGameInstance* GI = PC->GetGameInstance())
                        if (UArkSurveySubsystem* S = GI->GetSubsystem<UArkSurveySubsystem>())
                            if (S->IsSolarBodyPhotographed(Body)) return FSlateColor(ShutterReady);
            }
            return FSlateColor(Body == EArkSolarBody::S00_Overview ? FLinearColor(0.18f, 0.28f, 0.44f, 0.92f) : PanelBg);
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (Body == EArkSolarBody::S00_Overview) return FSlateColor(AccentAmberBorder);
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::SolarSystem_Cruise && Pawn->GetActiveSolarBody() == Body)
                        return FSlateColor(AccentCyanBorder);
            return FSlateColor(PanelBorder);
        }),
        Width, Height, FontSize);
}

TSharedRef<SWidget> SArkVoyageHUDWidget::BuildSolarRibbonPill(EArkSolarBody Body, const FString& ShortLabel, float Width)
{
    return BuildActionButton(
        FText::FromString(ShortLabel),
        FOnClicked::CreateLambda([this, Body]() {
            if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->WarpToSolarBody(Body);
            return FReply::Handled();
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::SolarSystem_Cruise && Pawn->GetActiveSolarBody() == Body)
                        return FSlateColor(AccentAmber);
            return FSlateColor(PanelBg);
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::SolarSystem_Cruise && Pawn->GetActiveSolarBody() == Body)
                        return FSlateColor(AccentAmberBorder);
            return FSlateColor(PanelBorder);
        }),
        Width, 38.0f, 15);
}

TSharedRef<SWidget> SArkVoyageHUDWidget::BuildGalacticBodyButton(
    EArkGalacticBody Body, const FString& CustomLabel, float Width, float Height, int32 FontSize)
{
    return BuildActionButton(
        TAttribute<FText>::CreateLambda([this, Body, CustomLabel]() {
            bool bDone = false;
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (UGameInstance* GI = PC->GetGameInstance())
                    if (UArkSurveySubsystem* S = GI->GetSubsystem<UArkSurveySubsystem>())
                        bDone = S->IsGalacticBodyPhotographed(Body);
            return FText::FromString(bDone ? (TEXT("✓") + CustomLabel) : CustomLabel);
        }),
        FOnClicked::CreateLambda([this, Body]() {
            if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->WarpToGalacticBody(Body);
            return FReply::Handled();
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
            {
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::Galactic_Cruise && Pawn->GetActiveGalacticBody() == Body)
                        return FSlateColor(AccentCyan);
                if (UGameInstance* GI = PC->GetGameInstance())
                    if (UArkSurveySubsystem* S = GI->GetSubsystem<UArkSurveySubsystem>())
                        if (S->IsGalacticBodyPhotographed(Body)) return FSlateColor(ShutterReady);
            }
            return FSlateColor(PanelBg);
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::Galactic_Cruise && Pawn->GetActiveGalacticBody() == Body)
                        return FSlateColor(AccentCyanBorder);
            return FSlateColor(PanelBorder);
        }),
        Width, Height, FontSize);
}

TSharedRef<SWidget> SArkVoyageHUDWidget::BuildGalacticRibbonPill(EArkGalacticBody Body, const FString& ShortLabel, float Width)
{
    return BuildActionButton(
        FText::FromString(ShortLabel),
        FOnClicked::CreateLambda([this, Body]() {
            if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->WarpToGalacticBody(Body);
            return FReply::Handled();
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::Galactic_Cruise && Pawn->GetActiveGalacticBody() == Body)
                        return FSlateColor(AccentAmber);
            return FSlateColor(PanelBg);
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::Galactic_Cruise && Pawn->GetActiveGalacticBody() == Body)
                        return FSlateColor(AccentAmberBorder);
            return FSlateColor(PanelBorder);
        }),
        Width, 38.0f, 14);
}

TSharedRef<SWidget> SArkVoyageHUDWidget::BuildExtragalacticBodyButton(
    EArkExtragalacticBody Body, const FString& CustomLabel, float Width, float Height, int32 FontSize)
{
    return BuildActionButton(
        TAttribute<FText>::CreateLambda([this, Body, CustomLabel]() {
            bool bDone = false;
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (UGameInstance* GI = PC->GetGameInstance())
                    if (UArkSurveySubsystem* S = GI->GetSubsystem<UArkSurveySubsystem>())
                        bDone = S->IsExtragalacticBodyPhotographed(Body);
            return FText::FromString(bDone ? (TEXT("✓") + CustomLabel) : CustomLabel);
        }),
        FOnClicked::CreateLambda([this, Body]() {
            if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->WarpToExtragalacticBody(Body);
            return FReply::Handled();
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
            {
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::Extragalactic_Cruise && Pawn->GetActiveExtragalacticBody() == Body)
                        return FSlateColor(FLinearColor(0.46f, 0.28f, 0.72f, 0.94f));
                if (UGameInstance* GI = PC->GetGameInstance())
                    if (UArkSurveySubsystem* S = GI->GetSubsystem<UArkSurveySubsystem>())
                        if (S->IsExtragalacticBodyPhotographed(Body)) return FSlateColor(ShutterReady);
            }
            return FSlateColor(PanelBg);
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::Extragalactic_Cruise && Pawn->GetActiveExtragalacticBody() == Body)
                        return FSlateColor(FLinearColor(0.84f, 0.68f, 1.0f, 0.94f));
            return FSlateColor(PanelBorder);
        }),
        Width, Height, FontSize);
}

TSharedRef<SWidget> SArkVoyageHUDWidget::BuildExtragalacticRibbonPill(EArkExtragalacticBody Body, const FString& ShortLabel, float Width)
{
    return BuildActionButton(
        FText::FromString(ShortLabel),
        FOnClicked::CreateLambda([this, Body]() {
            if (AArkVoyagePlayerController* PC = OwnerController.Get()) PC->WarpToExtragalacticBody(Body);
            return FReply::Handled();
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::Extragalactic_Cruise && Pawn->GetActiveExtragalacticBody() == Body)
                        return FSlateColor(AccentAmber);
            return FSlateColor(PanelBg);
        }),
        TAttribute<FSlateColor>::CreateLambda([this, Body]() -> FSlateColor {
            if (AArkVoyagePlayerController* PC = OwnerController.Get())
                if (AArkCameraPawn* Pawn = PC->GetArkPawn())
                    if (Pawn->GetTelemetry().Sector == EArkSectorKind::Extragalactic_Cruise && Pawn->GetActiveExtragalacticBody() == Body)
                        return FSlateColor(AccentAmberBorder);
            return FSlateColor(PanelBorder);
        }),
        Width, 38.0f, 14);
}

TSharedRef<SWidget> SArkVoyageHUDWidget::BuildActionButton(
    TAttribute<FText> LabelAttr, FOnClicked OnClick, TAttribute<FSlateColor> BgColor,
    TAttribute<FSlateColor> BorderColor, float MinWidth, float MinHeight, int32 FontSize)
{
    return SNew(SBox).MinDesiredWidth(MinWidth).MinDesiredHeight(MinHeight)
    [
        SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(BorderColor).Padding(FMargin(1.5f))
        [
            SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(BgColor).HAlign(HAlign_Center).VAlign(VAlign_Center)
            [
                SNew(SButton).IsFocusable(false).ButtonStyle(FCoreStyle::Get(), "NoBorder").ContentPadding(FMargin(6.0f, 5.0f)).OnClicked(OnClick)
                [ SNew(STextBlock).Text(LabelAttr).Font(MakeArkFont(FontSize, true)).ColorAndOpacity(TextPrimary) ]
            ]
        ]
    ];
}

void SArkVoyageHUDWidget::RebuildArchiveList()
{
    if (!ArchiveListBox.IsValid()) return;
    ArchiveListBox->ClearChildren();

    AArkVoyagePlayerController* PC = OwnerController.Get();
    UGameInstance* GI = PC ? PC->GetGameInstance() : nullptr;
    UArkSurveySubsystem* Survey = GI ? GI->GetSubsystem<UArkSurveySubsystem>() : nullptr;
    if (!Survey) return;

    const TArray<FArkPhotoReplayRecord>& Records = Survey->GetArchive();
    LastArchiveCount = Records.Num();
    if (Records.Num() == 0)
    {
        ArchiveListBox->AddSlot().AutoHeight().Padding(0, 8)
        [
            SNew(STextBlock)
            .Text(FText::FromString(TEXT("暂无归档快照 · 按右下角「拍照」保存深空明信片")))
            .Font(MakeArkFont(14, false)).WrapTextAt(310.0f).ColorAndOpacity(TextMuted)
        ];
        return;
    }

    for (int32 i = 0; i < Records.Num(); ++i)
    {
        const FArkPhotoReplayRecord& R = Records[i];
        const FString Title = FString::Printf(TEXT("[%s] %s"), *R.TimestampText, *R.SectorLabel);
        ArchiveListBox->AddSlot().AutoHeight().Padding(0, 0, 0, 8)
        [
            SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
            .BorderBackgroundColor(FLinearColor(0.08f, 0.13f, 0.21f, 0.88f)).Padding(FMargin(10.0f, 8.0f))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center)
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()
                    [ SNew(STextBlock).Text(FText::FromString(Title)).Font(MakeArkFont(14, true)).ColorAndOpacity(TextPrimary) ]
                    + SVerticalBox::Slot().AutoHeight()
                    [ SNew(STextBlock).Text(FText::FromString(R.SummaryText)).Font(MakeArkFont(13, false)).ColorAndOpacity(TextMuted) ]
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)
                [
                    BuildActionButton(FText::FromString(TEXT("复拍")),
                        FOnClicked::CreateLambda([this, i]() {
                            if (AArkVoyagePlayerController* ControllerPtr = OwnerController.Get())
                            {
                                ControllerPtr->ReplayArchivePhoto(i);
                            }
                            return FReply::Handled();
                        }), FSlateColor(AccentAmber), FSlateColor(AccentAmberBorder), 68.0f, 40.0f, 15)
                ]
            ]
        ];
    }
}

FText SArkVoyageHUDWidget::GetTelemetryText() const
{
    const AArkVoyagePlayerController* PC = OwnerController.Get();
    const float Fps = PC ? PC->GetSmoothedFps() : 0.0f;
    const FString RhiName = GDynamicRHI ? FString(GDynamicRHI->GetName()) : TEXT("RHI");
    if (GEngine && GEngine->GameViewport)
    {
        FVector2D ViewSz = FVector2D::ZeroVector;
        GEngine->GameViewport->GetViewportSize(ViewSz);
        if (ViewSz.X > 100.0f && ViewSz.Y > 100.0f)
        {
            return FText::FromString(FString::Printf(TEXT("%.0f FPS · %s · %d×%d"),
                Fps, *RhiName, FMath::RoundToInt(ViewSz.X), FMath::RoundToInt(ViewSz.Y)));
        }
    }
    return FText::FromString(FString::Printf(TEXT("%.0f FPS · %s"), Fps, *RhiName));
}

FText SArkVoyageHUDWidget::GetObjectiveText() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            return FText::FromString(Pawn->GetTelemetry().ObjectiveHint);
    return FText::GetEmpty();
}

FText SArkVoyageHUDWidget::GetToastText() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            return FText::FromString(Pawn->GetTelemetry().ToastMessage);
    return FText::GetEmpty();
}

FText SArkVoyageHUDWidget::GetLockLabel() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
        {
            if (Pawn->IsOrbitingBody()) return FText::FromString(TEXT("绕天体360°"));
            if (Pawn->IsCameraLockedToShip()) return FText::FromString(TEXT("锁定星舰"));
            return FText::FromString(TEXT("自由视角"));
        }
    return FText::FromString(TEXT("锁定星舰"));
}

FText SArkVoyageHUDWidget::GetFocalLabel() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            return FText::FromString(FString::Printf(TEXT("焦段 %.0fmm"), Pawn->GetFocalLengthMm()));
    return FText::FromString(TEXT("焦段 42mm"));
}

FText SArkVoyageHUDWidget::GetWavebandLabel() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            switch (Pawn->GetWaveband())
            {
            case EArkWaveband::Visible: return FText::FromString(TEXT("波段:可见光"));
            case EArkWaveband::Infrared: return FText::FromString(TEXT("波段:红外"));
            case EArkWaveband::Radar: return FText::FromString(TEXT("波段:雷达SAR"));
            case EArkWaveband::Radio: return FText::FromString(TEXT("波段:射电"));
            }
    return FText::FromString(TEXT("波段:可见光"));
}

FText SArkVoyageHUDWidget::GetZoomLabel() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
        {
            const float Meters = Pawn->GetOrbitDistanceMeters();
            if (Meters >= 1000000.0f) return FText::FromString(FString::Printf(TEXT("%.0f km"), Meters / 1000.0f));
            if (Meters >= 1000.0f) return FText::FromString(FString::Printf(TEXT("%.1f km"), Meters / 1000.0f));
            return FText::FromString(FString::Printf(TEXT("%.0f m"), Meters));
        }
    return FText::FromString(TEXT("1.7 km"));
}

FText SArkVoyageHUDWidget::GetShutterLabel() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
        {
            const EArkSectorKind S = Pawn->GetTelemetry().Sector;
            if (S == EArkSectorKind::LunarRidge_E06 || S == EArkSectorKind::SaturnIce_K09
                || S == EArkSectorKind::TitanRadar_S15 || S == EArkSectorKind::OrionRelay_G04
                || S == EArkSectorKind::Lensing_X09
                || (S == EArkSectorKind::Galactic_Cruise && Pawn->GetActiveGalacticBody() == EArkGalacticBody::G02_Sirius))
            {
                return FText::FromString(TEXT("拍摄取证"));
            }
        }
    return FText::FromString(TEXT("拍照留念"));
}

FText SArkVoyageHUDWidget::GetArchiveButtonLabel() const
{
    int32 Count = 0;
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (UGameInstance* GI = PC->GetGameInstance())
            if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                Count = Survey->GetArchive().Num();
    return FText::FromString(FString::Printf(TEXT("星碑(%d)"), Count));
}

FText SArkVoyageHUDWidget::GetProbeLightLabel() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            return FText::FromString(Pawn->IsProbeLightOn() ? TEXT("补光:开") : TEXT("补光:关"));
    return FText::FromString(TEXT("补光"));
}

FText SArkVoyageHUDWidget::GetStarfieldLabel() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
        {
            const float B = Pawn->GetStarfieldBrightness();
            if (B < 0.8f) return FText::FromString(TEXT("星场:柔和"));
            if (B < 1.8f) return FText::FromString(TEXT("星场:标准"));
            return FText::FromString(TEXT("星场:璀璨"));
        }
    return FText::FromString(TEXT("星场:柔和"));
}

FText SArkVoyageHUDWidget::GetHabitatLightLabel() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
        {
            const float H = Pawn->GetHabitatLightIntensity();
            if (H < 10.0f) return FText::FromString(TEXT("生态廊灯:微光"));
            if (H < 30.0f) return FText::FromString(TEXT("生态廊灯:标准"));
            return FText::FromString(TEXT("生态廊灯:璀璨"));
        }
    return FText::FromString(TEXT("生态廊灯:标准"));
}

FText SArkVoyageHUDWidget::GetResolutionLabel() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (UGameInstance* GI = PC->GetGameInstance())
            if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                return FText::FromString(FString::Printf(TEXT("分辨率：%s"), *Survey->GetResolutionDisplayLabel()));
    return FText::FromString(TEXT("分辨率：原生 100%"));
}

FText SArkVoyageHUDWidget::GetSolarProgressLabel() const
{
    int32 Done = 0;
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (UGameInstance* GI = PC->GetGameInstance())
            if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                Done = Survey->GetPhotographedSolarCount();
    return FText::FromString(FString::Printf(TEXT("第一、二幕 · 太阳 + 八大行星 + 7 卫星（打卡 %d/16）"), Done));
}

FText SArkVoyageHUDWidget::GetGalacticProgressLabel() const
{
    int32 Done = 0;
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (UGameInstance* GI = PC->GetGameInstance())
            if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                Done = Survey->GetPhotographedGalacticCount();
    return FText::FromString(FString::Printf(TEXT("第三、四幕 · 银河系 12 真三维奇观（打卡 %d/12）"), Done));
}

FText SArkVoyageHUDWidget::GetExtragalacticProgressLabel() const
{
    int32 Done = 0;
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (UGameInstance* GI = PC->GetGameInstance())
            if (UArkSurveySubsystem* Survey = GI->GetSubsystem<UArkSurveySubsystem>())
                Done = Survey->GetPhotographedExtragalacticCount();
    return FText::FromString(FString::Printf(TEXT("第五幕 · 河外 8 大真三维星系与引力透镜深场（打卡 %d/8）"), Done));
}

FText SArkVoyageHUDWidget::GetRibbonToggleLabel() const
{
    return FText::FromString(bRibbonExpanded ? TEXT("天体栏 ▲") : TEXT("天体栏 ▼"));
}

FText SArkVoyageHUDWidget::GetControlsToggleLabel() const
{
    return FText::FromString(bControlsExpanded ? TEXT("收起 ▼") : TEXT("操控 ▲"));
}

FText SArkVoyageHUDWidget::GetG02BaselineLabel() const
{
    int32 Cnt = 0;
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            Cnt = Pawn->GetTelemetry().G02BaselineCount;
    return FText::FromString(FString::Printf(TEXT("定位基线 (%d/2)"), Cnt));
}

FText SArkVoyageHUDWidget::GetG04DeployLabel() const
{
    int32 Cnt = 0;
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            Cnt = Pawn->GetTelemetry().G04RelayCount;
    return FText::FromString(FString::Printf(TEXT("投放航标 (%d/3)"), Cnt));
}

FText SArkVoyageHUDWidget::GetX09LockArcLabel() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            if (!Pawn->GetTelemetry().X09AimedArcId.IsEmpty())
                return FText::FromString(FString::Printf(TEXT("锁定弧像 %s"), *Pawn->GetTelemetry().X09AimedArcId));
    return FText::FromString(TEXT("锁定弧像"));
}

EVisibility SArkVoyageHUDWidget::GetMainHudVisibility() const { return bCleanPhotoMode ? EVisibility::Collapsed : EVisibility::SelfHitTestInvisible; }
EVisibility SArkVoyageHUDWidget::GetBottomControlsVisibility() const { return bControlsExpanded && !HasOpenPanel() ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; }
EVisibility SArkVoyageHUDWidget::GetRibbonToggleVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
        {
            const EArkSectorKind S = Pawn->GetTelemetry().Sector;
            if (S == EArkSectorKind::SolarSystem_Cruise
                || S == EArkSectorKind::Galactic_Cruise
                || S == EArkSectorKind::Extragalactic_Cruise)
            {
                return EVisibility::Visible;
            }
        }
    return EVisibility::Collapsed;
}
EVisibility SArkVoyageHUDWidget::GetStarMapDrawerVisibility() const { return bStarMapDrawerOpen ? EVisibility::Visible : EVisibility::Collapsed; }
EVisibility SArkVoyageHUDWidget::GetSolarTabVisibility() const { return StarMapTabIndex == 0 ? EVisibility::Visible : EVisibility::Collapsed; }
EVisibility SArkVoyageHUDWidget::GetGalacticTabVisibility() const { return StarMapTabIndex == 1 ? EVisibility::Visible : EVisibility::Collapsed; }
EVisibility SArkVoyageHUDWidget::GetExtragalacticTabVisibility() const { return StarMapTabIndex == 2 ? EVisibility::Visible : EVisibility::Collapsed; }
EVisibility SArkVoyageHUDWidget::GetSolarRibbonVisibility() const
{
    if (!bRibbonExpanded) return EVisibility::Collapsed;
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            if (Pawn->GetTelemetry().Sector == EArkSectorKind::SolarSystem_Cruise)
                return EVisibility::Visible;
    return EVisibility::Collapsed;
}
EVisibility SArkVoyageHUDWidget::GetGalacticRibbonVisibility() const
{
    if (!bRibbonExpanded) return EVisibility::Collapsed;
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            if (Pawn->GetTelemetry().Sector == EArkSectorKind::Galactic_Cruise)
                return EVisibility::Visible;
    return EVisibility::Collapsed;
}
EVisibility SArkVoyageHUDWidget::GetExtragalacticRibbonVisibility() const
{
    if (!bRibbonExpanded) return EVisibility::Collapsed;
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            if (Pawn->GetTelemetry().Sector == EArkSectorKind::Extragalactic_Cruise)
                return EVisibility::Visible;
    return EVisibility::Collapsed;
}
EVisibility SArkVoyageHUDWidget::GetOpticsDrawerVisibility() const { return bOpticsDrawerOpen ? EVisibility::Visible : EVisibility::Collapsed; }
EVisibility SArkVoyageHUDWidget::GetArchiveDrawerVisibility() const { return bArchiveDrawerOpen ? EVisibility::Visible : EVisibility::Collapsed; }

EVisibility SArkVoyageHUDWidget::GetMoveStickVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            if (Pawn->GetTelemetry().Sector == EArkSectorKind::RigCheck_V7 && Pawn->IsCameraLockedToShip())
                return EVisibility::Collapsed;
    return EVisibility::Visible;
}

EVisibility SArkVoyageHUDWidget::GetLockButtonVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            return Pawn->SupportsShipLockToggle() ? EVisibility::Visible : EVisibility::Collapsed;
    return EVisibility::Visible;
}

EVisibility SArkVoyageHUDWidget::GetAltitudeVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
        {
            const EArkSectorKind S = Pawn->GetTelemetry().Sector;
            if (S == EArkSectorKind::Lensing_X09 || S == EArkSectorKind::TitanRadar_S15 || Pawn->IsOrbitingBody())
                return EVisibility::Collapsed;
        }
    return GetMoveStickVisibility();
}

EVisibility SArkVoyageHUDWidget::GetZoomQuickBarVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            if (Pawn->IsOrbitingBody() || Pawn->IsCameraLockedToShip())
                return EVisibility::Visible;
    return EVisibility::Collapsed;
}

EVisibility SArkVoyageHUDWidget::GetS01SunBandVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            if (Pawn->GetTelemetry().Sector == EArkSectorKind::SolarSystem_Cruise
                && Pawn->GetActiveSolarBody() == EArkSolarBody::S01_Sun)
                return EVisibility::Visible;
    return EVisibility::Collapsed;
}

EVisibility SArkVoyageHUDWidget::GetS15QuickControlsVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            if (Pawn->GetTelemetry().Sector == EArkSectorKind::TitanRadar_S15) return EVisibility::Visible;
    return EVisibility::Collapsed;
}

EVisibility SArkVoyageHUDWidget::GetG02QuickControlsVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            if (Pawn->GetTelemetry().Sector == EArkSectorKind::Galactic_Cruise
                && Pawn->GetActiveGalacticBody() == EArkGalacticBody::G02_Sirius)
                return EVisibility::Visible;
    return EVisibility::Collapsed;
}

EVisibility SArkVoyageHUDWidget::GetG04QuickControlsVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            if (Pawn->GetTelemetry().Sector == EArkSectorKind::OrionRelay_G04) return EVisibility::Visible;
    return EVisibility::Collapsed;
}

EVisibility SArkVoyageHUDWidget::GetX09QuickControlsVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            if (Pawn->GetTelemetry().Sector == EArkSectorKind::Lensing_X09) return EVisibility::Visible;
    return EVisibility::Collapsed;
}

EVisibility SArkVoyageHUDWidget::GetCrosshairVisibility() const
{
    if (bCleanPhotoMode) return EVisibility::Collapsed;
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
        {
            const EArkSectorKind S = Pawn->GetTelemetry().Sector;
            if (S == EArkSectorKind::Lensing_X09 || S == EArkSectorKind::SaturnIce_K09)
                return EVisibility::HitTestInvisible;
        }
    return EVisibility::Collapsed;
}

EVisibility SArkVoyageHUDWidget::GetToastVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            return Pawn->GetTelemetry().ToastRemainingSec > 0.0f ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
    return EVisibility::Collapsed;
}

FSlateColor SArkVoyageHUDWidget::GetToastBgColor() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            return Pawn->GetTelemetry().bToastIsSuccess
                ? FSlateColor(FLinearColor(0.10f, 0.48f, 0.32f, 0.94f))
                : FSlateColor(FLinearColor(0.68f, 0.18f, 0.15f, 0.94f));
    return FSlateColor(PanelBg);
}

FSlateColor SArkVoyageHUDWidget::GetLockBgColor() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
        {
            if (Pawn->IsOrbitingBody()) return FSlateColor(FLinearColor(0.14f, 0.44f, 0.54f, 0.94f));
            return Pawn->IsCameraLockedToShip() ? FSlateColor(AccentCyan) : FSlateColor(PanelBg);
        }
    return FSlateColor(AccentCyan);
}

FSlateColor SArkVoyageHUDWidget::GetShutterBgColor() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
        {
            const FArkSurveyTelemetry& T = Pawn->GetTelemetry();
            const bool bReady =
                (T.Sector == EArkSectorKind::LunarRidge_E06 && T.bTargetInFrame && T.bLineOfSightClear && T.E06LateralMeters >= 1.8f) ||
                (T.Sector == EArkSectorKind::SaturnIce_K09 && T.bK09GateEnterPassed && T.bK09GateExitPassed && T.bK09FractureAimed) ||
                (T.Sector == EArkSectorKind::TitanRadar_S15 && T.bS15LakeInFrame && T.bS15WavebandValid && T.bS15ExposureValid) ||
                (T.Sector == EArkSectorKind::OrionRelay_G04 && T.bG04Connected) ||
                (T.Sector == EArkSectorKind::Galactic_Cruise && T.ActiveGalacticBody == EArkGalacticBody::G02_Sirius && T.bG02BaselineValid) ||
                (T.Sector == EArkSectorKind::Lensing_X09 && T.bX09PairMatched);
            if (bReady) return FSlateColor(ShutterReady);
        }
    return FSlateColor(AccentAmber);
}

FSlateColor SArkVoyageHUDWidget::GetShutterFlashColor() const
{
    float Alpha = 0.0f;
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            Alpha = Pawn->GetShutterFlashAlpha() * 0.65f;
    return FSlateColor(FLinearColor(1.0f, 0.98f, 0.92f, Alpha));
}

EVisibility SArkVoyageHUDWidget::GetShutterFlashVisibility() const
{
    if (const AArkVoyagePlayerController* PC = OwnerController.Get())
        if (const AArkCameraPawn* Pawn = PC->GetArkPawn())
            return Pawn->GetShutterFlashAlpha() > 0.01f ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
    return EVisibility::Collapsed;
}
