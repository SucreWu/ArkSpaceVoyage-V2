#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"

class UProceduralMeshComponent;
class UMaterialInstanceDynamic;

// 舱内几何以米为单位。静态部件共用一个网格，只有带独立枢轴的机构单独提交。
struct FArkPart
{
    FVector Pivot = FVector::ZeroVector;
    FRotator Turn = FRotator::ZeroRotator;
    FVector Slide = FVector::ZeroVector;
    TArray<FVector> Points, Normals;
    TArray<int32> Indices;
    TArray<FVector2D> Light, Plan, Level;
    TArray<FColor> Paint;
};

struct FArkRoom
{
    FArkRoom() { Parts.AddDefaulted(); }
    int32 Current = 0;
    int32 HydroReserve = INDEX_NONE;
    TArray<FArkPart> Parts;
    TArray<FBox2D> Obstacles;

    static uint32 Glow(uint32 Color, float Power)
    {
        return (Color & 0xffffffu) | (uint32(FMath::Clamp(FMath::RoundToInt(Power*32.f), 1, 255)) << 24);
    }
    void BeginMotion(FVector Pivot, FRotator Delta, FVector Offset = FVector::ZeroVector);
    void EndMotion() { Current = 0; }
    void Block(double X1, double Y1, double X2, double Y2);
    void Tri(FVector A, FVector B, FVector C, uint32 Color);
    void Quad(FVector A, FVector B, FVector C, FVector D, uint32 Color);
    void Box(FVector Center, FVector Size, uint32 Color, FRotator Rot = FRotator::ZeroRotator);
    void Beam(FVector A, FVector B, double Width, double Height, uint32 Color);
    void Cylinder(FVector Center, double Radius, double Height, uint32 Color, int32 Sides = 32,
                  FRotator Rot = FRotator::ZeroRotator);
    void Arc(FVector Center, double InnerRadius, double OuterRadius, double Height,
             double StartDeg, double EndDeg, uint32 Color, int32 Steps = 48, FRotator Rot = FRotator::ZeroRotator);

private:
    void Face(const FVector* Points, int32 Count, uint32 Color);
};

void BuildAnnex(FArkRoom& R, bool bPilot = false);
bool AnnexFloor(double X, double Y, float Opening);
