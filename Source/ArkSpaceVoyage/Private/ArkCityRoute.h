#pragma once

#include "CoreMinimal.h"

// 脚底沿用正式工程的米制坐标。只在这里把 UE 的沿街、向右转换为设计图的向右、沿街。
namespace ArkCityRoute
{
    enum class EPort : uint8 { None, Lift, Suit, Annex, Lobby };

    // 平面图沿街坐标。门牌、有效区域与返程落点共用两个梯口的中线。
    constexpr double SuitY = 30.;
    constexpr double D08Y = 6.;
    constexpr double UpperZ = 18.0;
    constexpr double Radius = 0.25;

    inline FVector Deck(double Right, double Along, double Height = 0.)
    {
        return FVector(Along, Right, Height);
    }

    inline FVector2D Plan(const FVector& Feet)
    {
        return FVector2D(Feet.Y, Feet.X);
    }

    bool CanStand(const FVector& Feet, bool bUpper, bool bDoorClear);
    bool NeedsDoor(const FVector& Feet);
    bool IsInside(const FVector& Feet);
    EPort Port(const FVector& Feet, bool bUpper);
    // 广场两处客梯共用同一面向判断。返程从梯厢向外看时能直接走出。
    EPort Interaction(const FVector& Feet, bool bUpper, const FRotator& Look);
    FVector Landing(bool bAnnex, FRotator& Look);
}
