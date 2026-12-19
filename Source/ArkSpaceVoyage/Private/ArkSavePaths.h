#pragma once

#include "CoreMinimal.h"
#include "HAL/FileManager.h"
#include "Misc/App.h"
#include "Misc/Paths.h"

#if PLATFORM_ANDROID
extern FString GOBBFilePathBase;
#if UE_BUILD_SHIPPING
extern FString GExternalFilePath;
#endif
#endif

namespace ArkSavePaths
{
    // 只读兼容旧包可见的存档目录。新包只在 ProjectSavedDir 下写入，不移动或覆盖旧文件。
    inline FString Previous()
    {
#if PLATFORM_ANDROID
        const FString Project = FApp::GetProjectName();
        const FString Suffix = FPaths::Combine(TEXT("UnrealGame"),Project,Project,TEXT("Saved"));
#if UE_BUILD_SHIPPING
        // 发行构建使用内部目录，先检查同包名开发构建的外部专属目录。
        if (!GExternalFilePath.IsEmpty())
        {
            const FString External = GExternalFilePath / Suffix;
            if (IFileManager::Get().DirectoryExists(*(External / TEXT("StarStele")))) return External;
        }
#endif
        if (!GOBBFilePathBase.IsEmpty())
        {
            const FString Legacy = GOBBFilePathBase / Suffix;
            if (IFileManager::Get().DirectoryExists(*Legacy)) return Legacy;
        }
#endif
        return {};
    }
}
