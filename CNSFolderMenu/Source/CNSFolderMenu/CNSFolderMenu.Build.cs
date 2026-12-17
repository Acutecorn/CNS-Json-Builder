using UnrealBuildTool;

public class CNSFolderMenu : ModuleRules
{
	public CNSFolderMenu(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PrivateDependencyModuleNames.AddRange(new string[]
		{
			"Core", "CoreUObject", "Engine", "Slate", "SlateCore",
			"EditorStyle", "UnrealEd", "ContentBrowser"
		});
	}
}
