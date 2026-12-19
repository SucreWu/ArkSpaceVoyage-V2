#include "ArkCrewPose.h"

#include "Components/PoseableMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "ReferenceSkeleton.h"

FTransform FArkCrewTrack::Read(int32 Index, int32 Next, float Weight) const
{
    const FVector3f P = Positions.Num() == 1 ? Positions[0] :
        FMath::Lerp(Positions[Index], Positions[Next], Weight);
    const FQuat4f Q = Rotations.Num() == 1 ? Rotations[0] :
        FQuat4f::FastLerp(Rotations[Index], Rotations[Next], Weight).GetNormalized();
    return FTransform(FQuat(Q), FVector(P));
}

bool UArkCrewPose::Matches(const USkeletalMesh& Mesh, const FString& Hash, int32 Count, int32 Hz) const
{
    const FReferenceSkeleton& Ref = Mesh.GetRefSkeleton();
    if (Hash.Len() != 40 || Hash != SourceHash || Frames != Count || Rate != Hz ||
        Frames < 2 || Tracks.IsEmpty() || Ref.GetNum() != Tracks.Num()) return false;
    for (int32 I = 0; I < Tracks.Num(); ++I)
    {
        const FArkCrewTrack& Track = Tracks[I];
        if (Track.Bone != Ref.GetBoneName(I) || Track.Parent != Ref.GetParentIndex(I) ||
            (Track.Positions.Num() != 1 && Track.Positions.Num() != Frames) ||
            (Track.Rotations.Num() != 1 && Track.Rotations.Num() != Frames)) return false;
        for (const FVector3f& P : Track.Positions)
        {
            if (P.ContainsNaN()) return false;
        }
        for (const FQuat4f& Q : Track.Rotations)
        {
            if (Q.ContainsNaN() || !Q.IsNormalized()) return false;
        }
    }
    return true;
}

void UArkCrewPose::Apply(UPoseableMeshComponent& Body, int32 Index, int32 Next, float Weight) const
{
    TArray<FTransform>& Bones = Body.BoneSpaceTransforms;
    if (Bones.Num() != Tracks.Num()) return;
    for (int32 I = 0; I < Bones.Num(); ++I)
    {
        Bones[I] = Tracks[I].Read(Index, Next, Weight);
    }
    Body.MarkRefreshTransformDirty();
}
