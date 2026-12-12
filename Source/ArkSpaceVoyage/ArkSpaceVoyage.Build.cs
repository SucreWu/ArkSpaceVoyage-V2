using UnrealBuildTool;

public class ArkSpaceVoyage : ModuleRules
{
    public ArkSpaceVoyage(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.NoPCHs;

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
