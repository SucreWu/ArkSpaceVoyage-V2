#include "ArkVoyageGameMode.h"

#include "ArkCameraPawn.h"
#include "ArkVoyagePlayerController.h"

AArkVoyageGameMode::AArkVoyageGameMode()
{
    DefaultPawnClass = AArkCameraPawn::StaticClass();
    PlayerControllerClass = AArkVoyagePlayerController::StaticClass();
    HUDClass = nullptr;
}
