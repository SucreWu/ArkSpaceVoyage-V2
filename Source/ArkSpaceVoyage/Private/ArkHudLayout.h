#pragma once

#include "CoreMinimal.h"
#include "Layout/Margin.h"

namespace ArkHud
{
    inline constexpr int32 Percentages[] = {100, 110, 120, 130, 140};
    inline constexpr int32 DefaultPercent = 120;

    inline int32 CheckPercent(int32 Value)
    {
        for (int32 Option : Percentages)
        {
            if (Value == Option) return Value;
        }
        return DefaultPercent;
    }

    struct FLayout
    {
        float Scale;
        FMargin Margin;
        FVector2D Available;
    };

    // 输入和留白都在外层视口中测量。控件缩放只改变按钮和热区，四个角在所有档位下保持相同距离。
    inline FLayout Fit(FVector2D Size, float BaseScale, int32 Percent, bool bAboard, FMargin Safe)
    {
        const float Short = static_cast<float>(FMath::Min(Size.X, Size.Y));
        const auto Inset = [Short](float Edge, float MinRatio)
        {
            // 圆角信息不全时仍留出指尖空间。正常上报时只在系统安全线内多留一道窄缝。
            const float Reported = FMath::IsFinite(Edge) ? FMath::Clamp(Edge, 0.f, Short * .30f) : 0.f;
            return FMath::Max(Short * MinRatio, Reported + Short * .012f);
        };
        const FMargin Edge(Inset(Safe.Left, .075f), Inset(Safe.Top, .045f),
                           Inset(Safe.Right, .075f), Inset(Safe.Bottom, .045f));
        const FVector2D Room(Size.X - Edge.Left - Edge.Right, Size.Y - Edge.Top - Edge.Bottom);
        // 预留最大档下的双侧工具栏、面板和触控空间，换档过程中避免到达上限后相邻两档尺寸相同。
        const double Limit = FMath::Min(Room.X / (bAboard ? 956. : 1148.), Room.Y / (bAboard ? 488. : 532.));
        const float Unit = FMath::Max(.01f, FMath::Min(BaseScale, static_cast<float>(Limit)));
        const float Scale = Unit * CheckPercent(Percent) / 100.f;
        return {Scale, Edge * (1.f / Scale), Room / Scale};
    }
}
