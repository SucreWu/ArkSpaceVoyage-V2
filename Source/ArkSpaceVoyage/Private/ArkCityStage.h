#pragma once

#include "ArkCityRoute.h"
#include "UObject/WeakObjectPtr.h"

class AActor;
class UDirectionalLightComponent;
class UMaterialInstanceDynamic;
class UMeshComponent;
class UPoseableMeshComponent;
class UArkCrewPose;
class FJsonObject;

// 本对象只保留观察指针。组件归属同一舱段 Actor，动态材质和动画由对应的网格组件持有。
class FArkCityStage
{
public:
    bool Build(AActor* Stage, AActor* Viewer, TArray<UMaterialInstanceDynamic*>& Frames);
    void SetDay(float Day);
    void SetActive(bool bActive);
    void Advance(float Dt, FVector& Feet, FRotator& Look);
    void StartLift(const FVector& Feet, const FRotator& Look);
    bool CanStep(const FVector& Feet) const;
    bool Moving() const { return Trip >= 0.f; }
    bool Upper() const { return bUpper; }
    FString Tip(const FVector& Feet, const FRotator& Look) const;

private:
    struct FSample
    {
        FLinearColor Phase;
        FVector Bag;
        FVector Train;
        // Z 位移、首层门和高台门各自的闭合量，单位厘米。
        FVector Lift;
    };

    struct FPerson
    {
        TWeakObjectPtr<UPoseableMeshComponent> Body;
        TWeakObjectPtr<UArkCrewPose> Pose;
    };

    struct FTrack
    {
        TWeakObjectPtr<UMeshComponent> Mesh;
        FVector Origin = FVector::ZeroVector;
        void Offset(const FVector& Value) const;
    };

    bool AddPiece(AActor* Stage, AActor* Viewer, const FJsonObject& Item);
    void MoveScene(float Frame);
    void MoveLift(float Frame, FVector& Feet);
    void UpdateDoor(float Dt, const FVector& Feet);

    TArray<FSample> Samples;
    TMap<FName, TWeakObjectPtr<UMaterialInstanceDynamic>> Materials;
    TArray<FPerson> People;
    TWeakObjectPtr<UDirectionalLightComponent> Sun;
    TWeakObjectPtr<UMeshComponent> Beams;
    float AppliedDay = -1.f;
    TMap<FName, FTrack> Tracks;
    FVector TripStart = FVector::ZeroVector;
    FRotator TripView = FRotator::ZeroRotator;
    float Trip = -1.f;
    float Motion = 51.f;
    float Door = 0.f;
    bool bUpper = false;
};
