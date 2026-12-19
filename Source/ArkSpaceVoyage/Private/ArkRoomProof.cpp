#include "ArkRoomSet.h"

#if WITH_EDITOR
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

// 仅用于带专用参数的编辑器离屏核查。临时资产与测试相机不会登记进角色、关卡或存档。
namespace
{
    void InspectRoom(const TArray<FString>& Args, UWorld* World)
    {
        if (!World || !World->IsGameWorld() || Args.Num() != 3 || !FParse::Param(FCommandLine::Get(), TEXT("ArkCabinLab"))) return;
        using ArkRooms::EDeck;
        static TWeakObjectPtr<AActor> Stage;
        static TWeakObjectPtr<ACameraActor> Camera;
        const EDeck Choices[] = {EDeck::Suit, EDeck::Med, EDeck::Gym, EDeck::Command, EDeck::Annex, EDeck::Vista};
        const int32 Index = FCString::Atoi(*Args[0]);
        if (Index < 0 || Index >= static_cast<int32>(UE_ARRAY_COUNT(Choices))) return;
        const EDeck Deck = Choices[Index];
        APlayerController* PC = World->GetFirstPlayerController();
        if (!PC) return;
        if (Stage.IsValid() && Stage->GetWorld() == World) Stage->Destroy();
        FActorSpawnParameters Params;
        Params.ObjectFlags |= RF_Transient;
        Stage = World->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Params);
        if (!Stage.IsValid()) return;
        USceneComponent* Root = NewObject<USceneComponent>(Stage.Get());
        Root->SetMobility(EComponentMobility::Static);
        Stage->SetRootComponent(Root);
        Root->RegisterComponent();
        FArkRoomLoad Loader;
        FArkRoomSet Pieces;
        if (!Loader.Preview(*Stage.Get(), Deck, Pieces))
        {
            UE_LOG(LogTemp, Error, TEXT("独立预览装配失败 %s"), ArkRooms::Title(Deck));
            return;
        }
        Pieces.Animate(Deck, 0.f, FCString::Atof(*Args[1]));
        Stage->Tags.Add(TEXT("RoomProofStage"));
        if (!Camera.IsValid() || Camera->GetWorld() != World)
        {
            Camera = World->SpawnActor<ACameraActor>(ACameraActor::StaticClass(), FTransform::Identity, Params);
            if (!Camera.IsValid()) return;
            Camera->Tags.Add(TEXT("RoomProofEye"));
        }
        UCameraComponent* Lens = Camera->GetCameraComponent();
        Lens->bConstrainAspectRatio = false;
        Lens->bOverrideAspectRatioAxisConstraint = true;
        Lens->SetAspectRatioAxisConstraint(AspectRatio_MaintainXFOV);
        Lens->SetFieldOfView(FCString::Atof(*Args[2]));
        Lens->PostProcessSettings.bOverride_AutoExposureBias = true;
        Lens->PostProcessSettings.AutoExposureBias = 0.f;
        Lens->PostProcessSettings.bOverride_BloomIntensity = true;
        Lens->PostProcessSettings.BloomIntensity = .18f;
        PC->SetViewTarget(Camera.Get());
    }

    FAutoConsoleCommandWithWorldAndArgs ProofCommand(
        TEXT("ark.CabinLab"), TEXT("独立装配检查，依次传入房间号、门开度和视角"),
        FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&InspectRoom));
}
#endif
