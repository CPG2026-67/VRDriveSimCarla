// Copyright (c) 2026 Computer Vision Center (CVC) at the Universitat Autonoma
// de Barcelona (UAB).
//
// This work is licensed under the terms of the MIT license.
// For a copy, see <https://opensource.org/licenses/MIT>.

#pragma once

#include "CoreMinimal.h"
#include "Carla/Game/CarlaGameModeBase.h"
#include "DriveSimGameMode.generated.h"

/**
 * Game mode for the DriveSim scenario that properly spawns the VR Drive Pawn.
 */
UCLASS()
class CARLAUNREAL_API AdriveSimGameMode : public ACarlaGameModeBase
{
	GENERATED_BODY()

public:
	AdriveSimGameMode(const FObjectInitializer& ObjectInitializer);

protected:
	virtual void BeginPlay() override;
};
