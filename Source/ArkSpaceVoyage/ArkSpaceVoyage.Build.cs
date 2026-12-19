using UnrealBuildTool;

public class ArkSpaceVoyage : ModuleRules
{
    public ArkSpaceVoyage(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.NoPCHs;
        PrivateDependencyModuleNames.AddRange(new[] { "ImageCore", "ImageWrapper" });

        if (Target.bBuildEditor)
        {
            PrivateDependencyModuleNames.AddRange(new[]
            {
                "AssetRegistry", "UnrealEd", "MeshDescription", "StaticMeshDescription",
                "SkeletalMeshDescription", "AnimationCore", "SkeletalMeshUtilitiesCommon", "MeshUtilities"
            });
        }

        PublicDependencyModuleNames.AddRange(new string[]
        {
            "Core",
            "CoreUObject",
            "Engine",
            "InputCore",
            "Slate",
            "SlateCore",
            "RenderCore",
            "RHI",
            "Json",
            "JsonUtilities",
            "ProceduralMeshComponent"
        });
    }
}
