// Copyright (c) 2026 Computer Vision Center (CVC) at the Universitat Autonoma
// de Barcelona (UAB).
//
// This work is licensed under the terms of the MIT license.
// For a copy, see <https://opensource.org/licenses/MIT>.

#include "DriveSimGameMode.h"
#include "Kismet/GameplayStatics.h"

AdriveSimGameMode::AdriveSimGameMode(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	PrimaryActorTick.bCanEverTick = true;
	
	// Set the default pawn class to BP_User
	static ConstructorHelpers::FClassFinder<APawn> BP_UserClass(TEXT("/Game/DriveSim/BP_User"));
	if (BP_UserClass.Class)
	{
		DefaultPawnClass = BP_UserClass.Class;
		UE_LOG(LogTemp, Warning, TEXT("DriveSimGameMode: Set DefaultPawnClass to BP_User"));
	}
	else
	{
		UE_LOG(LogTemp, Error, TEXT("DriveSimGameMode: Failed to find BP_User blueprint!"));
	}
}

void AdriveSimGameMode::BeginPlay()
{
	Super::BeginPlay();
	UE_LOG(LogTemp, Warning, TEXT("DriveSimGameMode::BeginPlay - DefaultPawnClass is set to: %s"), 
		DefaultPawnClass ? *DefaultPawnClass->GetName() : TEXT("nullptr"));
}
