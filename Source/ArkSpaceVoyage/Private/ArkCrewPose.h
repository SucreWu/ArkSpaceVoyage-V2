#pragma once

#include "CoreMinimal.h"
#include "Engine/AssetUserData.h"
#include "ArkCrewPose.generated.h"

class UPoseableMeshComponent;
class USkeletalMesh;

// 变换相对于父骨骼，平移单位为厘米。常量通道只存一项，两类通道都不记录单位缩放。
USTRUCT()
struct FArkCrewTrack
{
    GENERATED_BODY()

    UPROPERTY()
    FName Bone;

    UPROPERTY()
    int32 Parent = INDEX_NONE;

    UPROPERTY()
    TArray<FVector3f> Positions;

    UPROPERTY()
    TArray<FQuat4f> Rotations;

    FTransform Read(int32 Index, int32 Next, float Weight) const;
};

// 随人物网格一起读取，避免单文件安卓包中的外部映射动画块，动作与纸袋共用场景时间轴。
UCLASS()
class UArkCrewPose : public UAssetUserData
{
    GENERATED_BODY()

public:
    UPROPERTY()
    FString SourceHash;

    UPROPERTY()
    int32 Frames = 0;

    UPROPERTY()
    int32 Rate = 0;

    UPROPERTY()
    TArray<FArkCrewTrack> Tracks;

    bool Matches(const USkeletalMesh& Mesh, const FString& Hash, int32 Count, int32 Hz) const;
    void Apply(UPoseableMeshComponent& Body, int32 Index, int32 Next, float Weight) const;
};
