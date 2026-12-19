#pragma once

#include "CoreMinimal.h"

class UStaticMeshComponent;

// 扫描头先升到头盔上方，托台再推出机体。收回时强制回正，避免背部换热箱碰到检修架。
struct FArkSuitStand
{
    UStaticMeshComponent* Body = nullptr;
    UStaticMeshComponent* Base = nullptr;
    FVector Home = FVector::ZeroVector;
    bool bInspect = false;
    bool bDetail = false;
    double Height = 1.68;
    double Zoom = 0.;
    double Aim = 0.;
    double Turn = 0.;
    double Stroke = 0.;

    bool Active() const { return bInspect || Stroke > 0.; }
    void Reset();
    void Drag(float Yaw, float Pitch);
    void Advance(UStaticMeshComponent& Scanner, double ScanZ, float Dt);
    double EyeZ() const { return FMath::Lerp(1.154, Height, Zoom); }
    float FieldOfView(double Aspect) const;
};
