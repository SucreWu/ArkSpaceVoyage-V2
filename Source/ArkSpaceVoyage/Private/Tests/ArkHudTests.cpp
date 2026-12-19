#include "ArkHudLayout.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FArkHudSafeArea, "Ark.Hud.SafeArea",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FArkHudSafeArea::RunTest(const FString& Parameters)
{
    TestEqual(TEXT("旧设备默认放大"), ArkHud::CheckPercent(0), 120);
    TestEqual(TEXT("非法配置可恢复"), ArkHud::CheckPercent(103), 120);
    const FVector2D Devices[] = {{2608,1200}, {1920,1080}, {1280,720}, {1600,1200}, {2960,1440}};
    for (const auto Size : Devices)
    {
        for (bool bAboard : {false, true})
        {
            const auto Base = FMath::Clamp(static_cast<float>(Size.Y)/(bAboard ? 640.f : 760.f), .9f, 2.15f);
            for (const auto Inset : {FMargin(0.f), FMargin(138,70,0,40), FMargin(22,12,162,76)})
            {
                float Last = 0.f;
                FMargin First;
                for (int32 Percent : ArkHud::Percentages)
                {
                    const auto Fit = ArkHud::Fit(Size, Base, Percent, bAboard, Inset);
                    const FMargin Edge = Fit.Margin * Fit.Scale;
                    if (Last == 0.f) First = Edge;
                    TestTrue(TEXT("字号与点击区域逐档放大"), Fit.Scale > Last);
                    Last = Fit.Scale;
                    TestTrue(TEXT("顶部与两侧不贴边"), Edge.Top >= Size.Y * .0449 && Edge.Left >= Size.Y * .0749
                        && Edge.Right >= Size.Y * .0749 && Edge.Bottom >= Size.Y * .0449);
                    TestTrue(TEXT("四边越过系统安全线"), Edge.Left > Inset.Left && Edge.Top > Inset.Top
                        && Edge.Right > Inset.Right && Edge.Bottom > Inset.Bottom);
                    TestTrue(TEXT("换档不侵占安全区"), FMath::IsNearlyEqual(First.Left, Edge.Left, .01f)
                        && FMath::IsNearlyEqual(First.Top, Edge.Top, .01f));
                    TestTrue(TEXT("还原物理尺寸"), FMath::IsNearlyEqual(Fit.Available.X * Fit.Scale + Edge.Left + Edge.Right, Size.X, .01)
                        && FMath::IsNearlyEqual(Fit.Available.Y * Fit.Scale + Edge.Top + Edge.Bottom, Size.Y, .01));
                }
            }
        }
    }
    return !HasAnyErrors();
}
#endif
