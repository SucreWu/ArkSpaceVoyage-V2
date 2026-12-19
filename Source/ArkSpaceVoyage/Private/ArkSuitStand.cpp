#include "ArkSuitStand.h"

#include "Components/StaticMeshComponent.h"

namespace
{
    constexpr double RailTravel = 98.4;
    constexpr double ParkedZ = 234.4;
    constexpr double Raised = .34;
    constexpr double Speed = .69;
    constexpr double TurnRate = 210.;
}

void FArkSuitStand::Reset()
{
    bInspect = false;
    bDetail = false;
    Height = 1.68;
    Aim = Turn = Zoom = Stroke = 0.;
    if (Body) Body->SetRelativeLocationAndRotation(Home, FRotator::ZeroRotator);
    if (Base) Base->SetRelativeLocationAndRotation(Home, FRotator::ZeroRotator);
}

void FArkSuitStand::Drag(float Yaw, float Pitch)
{
    if (!bInspect) return;
    Aim = FRotator::NormalizeAxis(Aim - Yaw * 1.72);
    if (bDetail) Height = FMath::Clamp(Height + Pitch * .014, .545, 1.789);
}

float FArkSuitStand::FieldOfView(double Aspect) const
{
    // 保持垂直取景范围，宽屏不会裁掉头盔和靴底。近看时上下滑动可依次查看每层结构。
    const double HalfTan = FMath::Lerp(.497, .214, Zoom);
    return static_cast<float>(FMath::RadiansToDegrees(2. * FMath::Atan(HalfTan * Aspect)));
}

void FArkSuitStand::Advance(UStaticMeshComponent& Scanner, double ScanZ, float Dt)
{
    const bool bWasActive = Active();
    if (bInspect || FMath::IsNearlyZero(Turn))
    {
        Stroke = FMath::Clamp(Stroke + Dt * (bInspect ? Speed : -Speed), 0., 1.);
    }
    const double Rise = FMath::SmoothStep(0., Raised, Stroke);
    Scanner.SetRelativeLocation(FVector(Home.X, Home.Y, FMath::Lerp(ScanZ, ParkedZ, Rise)));
    if (!bWasActive || !Base || !Body) return;

    // 先归零再退回。正背面切换和滑动都取最短角距离，避免跨过正负半圈时反转。
    const double Target = (bInspect && Stroke >= 1.) ? Aim : 0.;
    Turn = FRotator::NormalizeAxis(Turn + FMath::Clamp(FRotator::NormalizeAxis(Target - Turn), -TurnRate * Dt, TurnRate * Dt));
    Zoom = FMath::FInterpConstantTo(Zoom, (bInspect && bDetail) ? 1. : 0., double(Dt), 3.2);
    const FVector Position = Home - FVector(RailTravel * FMath::SmoothStep(Raised, 1., Stroke), 0, 0);
    const FRotator Orientation(0., Turn, 0.);
    Body->SetRelativeLocationAndRotation(Position, Orientation);
    Base->SetRelativeLocationAndRotation(Position, Orientation);
    if (!Active()) Reset();
}
