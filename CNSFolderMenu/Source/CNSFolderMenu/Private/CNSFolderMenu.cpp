#include "CoreMinimal.h"
#include "ContentBrowserModule.h"
#include "Editor.h"
#include "Engine/World.h"
#include "Framework/MultiBox/MultiBoxBuilder.h"
#include "Framework/MultiBox/MultiBoxExtender.h"
#include "Modules/ModuleManager.h"
#include "Textures/SlateIcon.h"

#define LOCTEXT_NAMESPACE "CNSFolderMenu"

// Only job: hand the right-clicked folder paths to the Python builder.
class FCNSFolderMenuModule : public IModuleInterface
{
public:
	virtual void StartupModule() override
	{
		FContentBrowserModule& ContentBrowser =
			FModuleManager::LoadModuleChecked<FContentBrowserModule>("ContentBrowser");
		auto& Extenders = ContentBrowser.GetAllPathViewContextMenuExtenders();
		Extenders.Add(FContentBrowserMenuExtender_SelectedPaths::CreateStatic(&FCNSFolderMenuModule::Extend));
		Handle = Extenders.Last().GetHandle();
	}

	virtual void ShutdownModule() override
	{
		if (FContentBrowserModule* ContentBrowser =
				FModuleManager::GetModulePtr<FContentBrowserModule>("ContentBrowser"))
		{
			const FDelegateHandle Mine = Handle;
			ContentBrowser->GetAllPathViewContextMenuExtenders().RemoveAll(
				[Mine](const FContentBrowserMenuExtender_SelectedPaths& D) { return D.GetHandle() == Mine; });
		}
	}

private:
	static TSharedRef<FExtender> Extend(const TArray<FString>& Paths)
	{
		TSharedRef<FExtender> Extender = MakeShared<FExtender>();
		Extender->AddMenuExtension(
			"PathViewFolderOptions", EExtensionHook::After, nullptr,
			FMenuExtensionDelegate::CreateStatic(&FCNSFolderMenuModule::AddEntry, Paths));
		return Extender;
	}

	static void AddEntry(FMenuBuilder& Menu, TArray<FString> Paths)
	{
		Menu.AddMenuEntry(
			LOCTEXT("Build", "Build CNS JSON"),
			LOCTEXT("BuildTip", "Open the Custom Nanosuit System JSON builder for this folder"),
			FSlateIcon(),
			FUIAction(FExecuteAction::CreateStatic(&FCNSFolderMenuModule::Run, Paths)));
	}

	static void Run(TArray<FString> Paths)
	{
		TArray<FString> Quoted;
		for (const FString& Path : Paths)
		{
			Quoted.Add(FString::Printf(TEXT("'%s'"), *Path.Replace(TEXT("'"), TEXT("\\'"))));
		}
		const FString Command = FString::Printf(
			TEXT("py import cns_builder; cns_builder.build([%s])"), *FString::Join(Quoted, TEXT(",")));
		GEditor->Exec(GEditor->GetEditorWorldContext().World(), *Command);
	}

	FDelegateHandle Handle;
};

#undef LOCTEXT_NAMESPACE

IMPLEMENT_MODULE(FCNSFolderMenuModule, CNSFolderMenu)
