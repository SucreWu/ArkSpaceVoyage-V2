#include "ArkCabinAlbum.h"
#include "ArkSavePaths.h"

#include "Async/Async.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#if PLATFORM_ANDROID
#include "Misc/DelayedAutoRegister.h"
#endif
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "ProceduralMeshComponent.h"

namespace
{
#if PLATFORM_ANDROID
    // 选片只保存文件名。与引擎启动时可能重置的画质配置、星碑主档分别维护。
    FString PhotoPreference()
    {
        return FPaths::ProjectSavedDir() / TEXT("ArkInterior/DisplayPhoto.txt");
    }

    bool ReadPreference(FString& Name)
    {
        const FString File = PhotoPreference();
        const int64 Bytes = IFileManager::Get().FileSize(*File);
        if (Bytes <= 0 || Bytes > 512 || !FFileHelper::LoadFileToString(Name, *File)) return false;
        Name.TrimStartAndEndInline();
        return !Name.IsEmpty() && Name == FPaths::GetCleanFilename(Name);
    }

    void WritePreference(const FString& Name)
    {
        if (Name.IsEmpty() || Name.Len() > 255 || Name != FPaths::GetCleanFilename(Name)) return;
        const FString File = PhotoPreference();
        if (!IFileManager::Get().MakeDirectory(*FPaths::GetPath(File), true)
            || !FFileHelper::SaveStringToFile(Name, *File, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
        {
            UE_LOG(LogTemp, Warning, TEXT("个人舱选片偏好未能写入，保留当前相册"));
        }
    }

    // 老安卓包可能只写入了自定义节。必须在 UGameUserSettings 校验和重置旧版本配置前取出选择。
    FDelayedAutoRegisterHelper PreserveAlbumChoice(
        EDelayedRegisterRunPhase::PreRHIInit, []()
        {
            FString Name;
            if (ReadPreference(Name)) return;
            const FString Old = FPaths::ProjectSavedDir() / TEXT("Config/Android/GameUserSettings.ini");
            if (!IFileManager::Get().FileExists(*Old)) return;
            FConfigFile Settings;
            Settings.Read(Old);
            if (Settings.GetString(TEXT("ArkInterior"), TEXT("DisplayPhoto"), Name))
            {
                WritePreference(Name);
                UE_LOG(LogTemp, Display, TEXT("启动时读取旧版相框选择 %s"), *FPaths::GetCleanFilename(Name));
            }
        });
#endif

    constexpr int32 CardCount = 3;
    constexpr int32 CacheCount = 5;
    constexpr int32 FrameWidth = 960;
    constexpr int32 FrameHeight = 540;

    FImage DecodeFrame(const FString& File, const TSharedPtr<IImageWrapper>& Decoder)
    {
        const double Start = FPlatformTime::Seconds();
        TArray<uint8> Data;
        IFileManager& Files = IFileManager::Get();
        const int64 Bytes = Files.FileSize(*File);
        if (!Decoder || Bytes < 57 || Bytes > 64 * 1024 * 1024 || !FFileHelper::LoadFileToArray(Data, *File)) return {};
        const double Read = FPlatformTime::Seconds();
        FImage Source;
        if (!Decoder->SetCompressed(Data.GetData(), Data.Num())
            || Decoder->GetWidth() <= 0 || Decoder->GetWidth() > 8192
            || Decoder->GetHeight() <= 0 || Decoder->GetHeight() > 8192
            || Decoder->GetWidth()*Decoder->GetHeight() > 16777216
            || !FImageUtils::DecompressImage(Data.GetData(), Data.Num(), Source)) return {};
        const double Decoded = FPlatformTime::Seconds();

        // 等比缩到可视范围，超宽或竖屏的留边只占相框，不裁掉原片上的内容。
        const double Scale = FMath::Min(double(FrameWidth)/Source.SizeX, double(FrameHeight)/Source.SizeY);
        const int32 W = FMath::Clamp(FMath::RoundToInt(Source.SizeX*Scale), 1, FrameWidth);
        const int32 H = FMath::Clamp(FMath::RoundToInt(Source.SizeY*Scale), 1, FrameHeight);
        FImage Small;
        FImageCore::ResizeTo(Source, Small, W, H, ERawImageFormat::BGRA8, EGammaSpace::sRGB);
        UE_LOG(LogTemp, Display, TEXT("相框缩图 %dx%d → %dx%d，读取 %.2f 解码 %.2f 缩放 %.2f 毫秒"),
            Source.SizeX, Source.SizeY, W, H, (Read-Start)*1000, (Decoded-Read)*1000, (FPlatformTime::Seconds()-Decoded)*1000);
        if (W == FrameWidth && H == FrameHeight) return Small;
        FImage Fit(FrameWidth, FrameHeight, ERawImageFormat::BGRA8, EGammaSpace::sRGB);
        for (FColor& Color : Fit.AsBGRA8()) Color = FColor(9, 12, 23);
        for (int32 Row = 0; Row < H; ++Row)
        {
            FMemory::Memcpy(Fit.GetPixelPointer((FrameWidth-W)/2, (FrameHeight-H)/2+Row),
                            Small.GetPixelPointer(0, Row), W*sizeof(FColor));
        }
        return Fit;
    }
}

bool FArkCabinAlbum::AddFrame(UProceduralMeshComponent* Mesh, TArray<UMaterialInstanceDynamic*>& Frames,
                              const FVector& Center, const FVector& Right, double Width)
{
    check(IsInGameThread());
    UMaterialInterface* Photo = LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Voyage/Interior/M_CabinPhoto.M_CabinPhoto"));
    if (!Photo) return false;
    UMaterialInstanceDynamic* Frame = UMaterialInstanceDynamic::Create(Photo,Mesh);
    if (!Frame) return false;
    const int32 Slot = Mesh->GetNumSections();
    const FVector X = Right*(Width*50.0);
    const FVector Z(0,0,Width*50.0*FrameHeight/FrameWidth);
    const FVector C = Center*100.0;
    Mesh->CreateMeshSection(Slot,{C-X+Z,C+X+Z,C+X-Z,C-X-Z},{0,1,2,0,2,3},{},
        {FVector2D(0,0),FVector2D(1,0),FVector2D(1,1),FVector2D(0,1)},{},{},false);
    Mesh->SetMaterial(Slot,Frame);
    Frames.Add(Frame);
    return true;
}

void FArkCabinAlbum::ReadAlbum()
{
    const FString Legacy = ArkSavePaths::Previous();
    TMap<FString,FString> Images;
    const auto Collect = [&Images](const FString& Saved)
    {
        const FString Dir = Saved / TEXT("Screenshots");
        TArray<FString> Files;
        IFileManager::Get().FindFiles(Files, *(Dir / TEXT("ArkPhoto_*.png")), true, false);
        for (const FString& File : Files) Images.Add(File,Dir / File);
    };
    if (!Legacy.IsEmpty()) Collect(Legacy);
    Collect(FPaths::ProjectSavedDir());
    Images.KeySort([](const FString& A, const FString& B){ return A > B; });
    for (const auto& Image : Images) Photos.Add(Image.Value);
    for (int32 I=0; I<CardCount; ++I)
    {
        Photos.Add(FPaths::ProjectContentDir() / FString::Printf(TEXT("Voyage/Interior/Postcards/Card%d.png"), I));
    }
    FString Name;
#if PLATFORM_ANDROID
    const bool bSavedChoice = ReadPreference(Name);
#else
    constexpr bool bSavedChoice = false;
#endif
    if (!bSavedChoice && !GConfig->GetString(TEXT("ArkInterior"), TEXT("DisplayPhoto"), Name, GGameUserSettingsIni) && !Legacy.IsEmpty())
    {
        FConfigFile Settings;
        Settings.Read(Legacy / TEXT("Config/Android/GameUserSettings.ini"));
        Settings.GetString(TEXT("ArkInterior"),TEXT("DisplayPhoto"),Name);
    }
    if (!Name.IsEmpty())
    {
        const int32 Index = Photos.IndexOfByPredicate([&Name](const FString& S){ return FPaths::GetCleanFilename(S)==Name; });
        if (Index != INDEX_NONE)
        {
            Selected = Index;
#if PLATFORM_ANDROID
            if (!bSavedChoice) WritePreference(Name);
#endif
        }
    }
    UE_LOG(LogTemp, Display, TEXT("登舰读取相框 %s，候选 %d 张"), *FPaths::GetCleanFilename(Photos[Selected]), Photos.Num());
}

void FArkCabinAlbum::Next()
{
    Selected = (Selected+1)%Photos.Num();
    const FString Name = FPaths::GetCleanFilename(Photos[Selected]);
#if PLATFORM_ANDROID
    WritePreference(Name);
#else
    GConfig->SetString(TEXT("ArkInterior"), TEXT("DisplayPhoto"), *Name, GGameUserSettingsIni);
    GConfig->Flush(false, GGameUserSettingsIni);
#endif
    UE_LOG(LogTemp, Display, TEXT("更新相框选择 %s"), *Name);
}

void FArkCabinAlbum::Refresh(const TArray<UMaterialInstanceDynamic*>& Frames)
{
    TArray<int32,TInlineAllocator<CardCount>> Page;
    for (int32 I=0; I<Frames.Num(); ++I)
    {
        const int32 Index = (Selected+I)%Photos.Num();
        Page.Add(Failed.Contains(Index) ? INDEX_NONE : Index);
    }

    // 先给有效照片留位，再为坏图挑一张本页尚未用到的明信片。
    bool bReady = true;
    for (int32& Index : Page)
    {
        if (Index==INDEX_NONE)
        {
            for (int32 Card=Photos.Num()-CardCount; Card<Photos.Num(); ++Card)
            {
                if (Failed.Contains(Card) || Page.Contains(Card)) continue;
                Index = Card;
                break;
            }
            if (Index==INDEX_NONE) continue;
        }
        if (Textures.Contains(Index))
        {
            Recent.RemoveSingle(Index);
            Recent.Add(Index);
            continue;
        }
        bReady = false;
        if (Loading!=INDEX_NONE) continue;
        Loading = Index;
        IImageWrapperModule& Module = FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
        Pending = Async(EAsyncExecution::ThreadPool, [File=Photos[Index], Decoder=Module.CreateImageWrapper(EImageFormat::PNG)]()
        {
            return DecodeFrame(File, Decoder);
        });
    }

    // 异步读取期间保持旧页完整。连按时只在同一游戏帧内切换到最后一次选择的整组照片。
    if (!bReady) return;
    for (int32 I=0; I<Page.Num(); ++I)
    {
        const int32 Index = Page[I];
        if (Index==INDEX_NONE) continue;
        UTexture2D* Texture = Textures.FindChecked(Index).Get();
        if (Frames[I]->K2_GetTextureParameterValue(TEXT("Image"))==Texture) continue;
        Frames[I]->SetTextureParameterValue(TEXT("Image"),Texture);
        UE_LOG(LogTemp, Display, TEXT("相框显示 %d/%d %s"),I+1,Frames.Num(),*FPaths::GetCleanFilename(Photos[Index]));
    }
}

void FArkCabinAlbum::Tick(const TArray<UMaterialInstanceDynamic*>& Frames)
{
    if (Loading == INDEX_NONE || !Pending.IsReady()) return;
    FImage Pixels = Pending.Consume();
    if (Pixels.RawData.IsEmpty())
    {
        Failed.Add(Loading);
        UE_LOG(LogTemp, Warning, TEXT("无法读取相框图像 %s，改用航行明信片"), *FPaths::GetCleanFilename(Photos[Loading]));
    }
    else if (UTexture2D* Texture = FImageUtils::CreateTexture2DFromImage(Pixels))
    {
        if (Recent.Num() >= CacheCount)
        {
            Textures.Remove(Recent[0]);
            Recent.RemoveAt(0);
        }
        Recent.Add(Loading);
        Textures.Add(Loading, TStrongObjectPtr<UTexture2D>(Texture));
    }
    else Failed.Add(Loading);
    Loading = INDEX_NONE;
    // 完成时重新按当前选择和舱段绑定，过时请求不能覆盖连按后的结果。
    Refresh(Frames);
}
