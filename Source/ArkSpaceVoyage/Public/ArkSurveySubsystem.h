#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "ArkVoyageTypes.h"
#include "ArkSurveySubsystem.generated.h"

class AArkCameraPawn;

// 只在快门与截图完成之间保留。先完成取证判定，收到写盘结果后再展示拍摄反馈。
struct FArkPhotoCapture
{
    FArkPhotoReplayRecord Record;
    TWeakObjectPtr<AArkCameraPawn> Camera;
    FString Message;
    double RequestedAt = 0;
    bool bSuccess = false;
    float Duration = 0;

    void SetMessage(FString Text, bool bPassed, float Seconds)
    {
        Message = MoveTemp(Text);
        bSuccess = bPassed;
        Duration = Seconds;
    }
};

UCLASS()
class ARKSPACEVOYAGE_API UArkSurveySubsystem : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;

    bool CanTakePhoto() const;
    void RequestPhoto(FArkPhotoCapture&& Capture);
    void InterruptPhoto();
    const TArray<FArkPhotoReplayRecord>& GetArchive() const { return PhotoArchive; }

    // 以下取证标记只修改本次拍摄的进度，截图完成或中断时统一存档。
    void MarkSectorCompleted(EArkSectorKind Sector);
    bool IsSectorCompleted(EArkSectorKind Sector) const;
    int32 GetCompletedSectorCount() const { return CompletedSectors.Num(); }

    // 太阳系 16 天体跃迁目标与打卡进度
    void SetPendingSolarBody(EArkSolarBody Body) { PendingSolarBody = Body; }
    EArkSolarBody GetPendingSolarBody() const { return PendingSolarBody; }
    void MarkSolarBodyPhotographed(EArkSolarBody Body);
    bool IsSolarBodyPhotographed(EArkSolarBody Body) const;
    int32 GetPhotographedSolarCount() const { return PhotographedSolarBodies.Num(); }
    bool HasDiscoveredSaturnRing() const { return bSaturnRingDiscovered; }

    // 银河系 12 奇观跃迁目标、图鉴打卡与 G02 双基线测绘进度
    void SetPendingGalacticBody(EArkGalacticBody Body) { PendingGalacticBody = Body; }
    EArkGalacticBody GetPendingGalacticBody() const { return PendingGalacticBody; }
    void MarkGalacticBodyPhotographed(EArkGalacticBody Body);
    bool IsGalacticBodyPhotographed(EArkGalacticBody Body) const;
    int32 GetPhotographedGalacticCount() const { return PhotographedGalacticBodies.Num(); }
    void MarkG02BaselineCompleted();
    bool IsG02BaselineCompleted() const { return bG02BaselineCompleted; }

    // 河外星系 8 大星系跃迁目标与打卡进度
    void SetPendingExtragalacticBody(EArkExtragalacticBody Body) { PendingExtragalacticBody = Body; }
    EArkExtragalacticBody GetPendingExtragalacticBody() const { return PendingExtragalacticBody; }
    void MarkExtragalacticBodyPhotographed(EArkExtragalacticBody Body);
    bool IsExtragalacticBodyPhotographed(EArkExtragalacticBody Body) const;
    int32 GetPhotographedExtragalacticCount() const { return PhotographedExtragalacticBodies.Num(); }

    void QueueReplayRecord(int32 ArchiveIndex);
    bool ConsumePendingReplay(FArkPhotoReplayRecord& OutRecord);

    // 应用内分辨率档位控制（默认 100% 屏幕原生分辨率，实时调整 3D 渲染分辨率且保持 UI 原生清晰）
    void ApplyMaxQualityAndResolution();
    EArkResolutionPreset GetResolutionPreset() const { return ResolutionPreset; }
    int32 GetResolutionPercent() const;
    FString GetResolutionDisplayLabel() const;
    EArkResolutionPreset CycleResolutionPreset();
    void SetResolutionPreset(EArkResolutionPreset NewPreset);

    static FString GetMapPathForSector(EArkSectorKind Sector);
    static FString GetDisplayNameForSector(EArkSectorKind Sector);
    static EArkSectorKind DetectSectorFromMapName(const FString& MapName);

    static FString GetSolarBodyCode(EArkSolarBody Body);
    static FString GetSolarBodyName(EArkSolarBody Body);
    static FString GetSolarBodyFact(EArkSolarBody Body);

    static FString GetGalacticBodyCode(EArkGalacticBody Body);
    static FString GetGalacticBodyName(EArkGalacticBody Body);
    static FString GetGalacticBodyFact(EArkGalacticBody Body);

    static FString GetExtragalacticBodyCode(EArkExtragalacticBody Body);
    static FString GetExtragalacticBodyName(EArkExtragalacticBody Body);
    static FString GetExtragalacticBodyFact(EArkExtragalacticBody Body);

private:
    void OnScreenshotProcessed();
    void FinishPhoto(bool bInterrupted);
    bool SaveArchiveToDisk() const;
    void LoadArchiveFromDisk();
    FString GetArchiveFilePath() const;

    TOptional<FArkPhotoCapture> PendingPhoto;
    int32 LastSequence = 0;
    TArray<FArkPhotoReplayRecord> PhotoArchive;
    TSet<EArkSectorKind> CompletedSectors;
    TSet<EArkSolarBody> PhotographedSolarBodies;
    TSet<EArkGalacticBody> PhotographedGalacticBodies;
    TSet<EArkExtragalacticBody> PhotographedExtragalacticBodies;
    EArkSolarBody PendingSolarBody = EArkSolarBody::S00_Overview;
    EArkGalacticBody PendingGalacticBody = EArkGalacticBody::G12_SgrA;
    EArkExtragalacticBody PendingExtragalacticBody = EArkExtragalacticBody::X01_Andromeda;
    bool bG02BaselineCompleted = false;
    bool bSaturnRingDiscovered = false;
    bool bHasPendingReplay = false;
    FArkPhotoReplayRecord PendingReplay;
    EArkResolutionPreset ResolutionPreset = EArkResolutionPreset::Native100;
};
