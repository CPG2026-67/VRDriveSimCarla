"""
drive.py
Drive the hero on a stock CARLA 0.9.15 server, with the feedback session and its
subtitles in the same window.

Reuses World, HUD, KeyboardControl and CameraManager from the server's own
manual_control.py, which `pixi run stock-session` copies to Temp/. Only the game
loop is ours: the window can be resized or made full screen (F11), and the
camera is respawned at the new size so the picture is never stretched.

Usage: python drive.py --res 1280x720 -n 15 --duration 300
"""

import argparse
import functools
import os
import sys
import textwrap
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import carla
import pygame
from pygame._sdl2.video import Window

import run_session
from feedback import Subtitles

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Temp"))
try:
    import stock_manual_control as mc
except ModuleNotFoundError:
    sys.exit("Temp/stock_manual_control.py is missing, run: pixi run stock-session")

# Respawning the camera on every step of a drag would flood the server, so wait
# until the window has kept one size this long.
RESIZE_SETTLE_S = 0.3


def resize(world: "mc.World", size: tuple[int, int]) -> None:
    """Rebuilds the HUD and the camera at the window's new size."""
    hud = world.hud
    show_info = hud._show_info
    # In place, because the sensors and the world tick callback hold this object.
    mc.HUD.__init__(hud, *size)
    hud._show_info = show_info

    old = world.camera_manager
    new = mc.CameraManager(world.player, hud, world._gamma)
    new.transform_index = old.transform_index
    if old.surface is not None:  # shown until the new camera's first frame
        new.surface = pygame.transform.scale(old.surface, size)
    old.sensor.stop()
    old.sensor.destroy()
    new.set_sensor(old.index, notify=False)
    world.camera_manager = new


@functools.lru_cache(maxsize=8)
def subtitle_fonts(height: int) -> tuple[pygame.font.Font, pygame.font.Font]:
    """Fonts sized to the window, so text is drawn at native size and stays sharp."""
    return pygame.font.Font(None, height // 15), pygame.font.Font(None, height // 21)


def draw_subtitles(display: pygame.Surface, subtitles: Subtitles) -> None:
    """Draws the line being spoken above the HUD notification bar."""
    line = subtitles.current()
    if line is None:
        return
    width, height = display.get_size()
    title_font, text_font = subtitle_fonts(height)
    images = [title_font.render(line[0], True, (255, 204, 0))]
    images += [text_font.render(row, True, (255, 255, 255)) for row in textwrap.wrap(line[1], 48)]

    panel = pygame.Surface(
        (max(i.get_width() for i in images) + 40, sum(i.get_height() + 6 for i in images) + 20),
        pygame.SRCALPHA,
    )
    panel.fill((0, 0, 0, 170))
    y = 10
    for image in images:
        panel.blit(image, ((panel.get_width() - image.get_width()) // 2, y))
        y += image.get_height() + 6
    display.blit(panel, ((width - panel.get_width()) // 2, height - panel.get_height() - 50))


def run_feedback(args: argparse.Namespace, subtitles: Subtitles, stop: threading.Event) -> None:
    """The feedback session, run in a thread so the window keeps drawing."""
    try:
        run_session.run(args, subtitles, stop)
    except RuntimeError as e:  # carla and run_session report failures this way
        print(f"[drive] Feedback stopped: {e}")
        subtitles.show("FEEDBACK OFF", str(e))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Drive with feedback in one window. Other options go to run_session.py."
    )
    parser.add_argument("--res", default="1280x720", help="Starting window size, WIDTHxHEIGHT")
    own, rest = parser.parse_known_args()
    args = run_session.parse_args(rest)
    size = tuple(int(x) for x in own.res.split("x"))

    pygame.init()
    pygame.display.set_mode(size, pygame.RESIZABLE)
    pygame.display.set_caption("Driving session")
    # ponytail: _sdl2 is pygame's experimental API, but toggle_fullscreen() recreates
    # the window and didn't restore its size on X11. This is SDL's desktop full screen.
    window = Window.from_display_module()
    fullscreen = False
    client = carla.Client(args.host, args.port)
    client.set_timeout(10.0)
    world_args = SimpleNamespace(
        sync=False, rolename="hero", filter=args.vehicle, generation="2", gamma=2.2
    )

    world = None
    session = None
    stop = threading.Event()
    try:
        world = mc.World(client.get_world(), mc.HUD(*size), world_args)
        controller = mc.KeyboardControl(world, False)
        subtitles = Subtitles()
        # Started after World, so run_session finds this hero instead of spawning one.
        session = threading.Thread(target=run_feedback, args=(args, subtitles, stop))
        session.start()

        clock = pygame.time.Clock()
        changed_at = 0.0
        while True:
            clock.tick_busy_loop(60)
            # manual_control only acts on KEYUP, so taking KEYDOWN here costs it nothing.
            for event in pygame.event.get(pygame.KEYDOWN):
                if event.key == pygame.K_F11:
                    fullscreen = not fullscreen
                    if fullscreen:
                        window.set_fullscreen(desktop=True)
                    else:
                        window.set_windowed()
            # parse_events reads the rest of the queue, so resizes are found by polling.
            if controller.parse_events(client, world, clock, False):
                return
            display = pygame.display.get_surface()
            if display.get_size() != size:
                size, changed_at = display.get_size(), time.time()
            if size != world.hud.dim and time.time() - changed_at > RESIZE_SETTLE_S:
                resize(world, size)

            world.tick(clock)
            frame = world.camera_manager.surface
            if frame is not None:
                if frame.get_size() != size:  # only until the camera catches up
                    frame = pygame.transform.scale(frame, size)
                display.blit(frame, (0, 0))
            world.hud.render(display)
            draw_subtitles(display, subtitles)
            pygame.display.flip()
    except KeyboardInterrupt:
        print("\n[drive] Stopped.")
    finally:
        stop.set()
        if session is not None:
            session.join()  # removes the NPCs and writes the report
        if world is not None:
            world.destroy()
        pygame.quit()


if __name__ == "__main__":
    main()
    # Everything is cleaned up by now. Skip interpreter teardown: CARLA's tick thread
    # (manual_control drops the callback id, so it can't be removed) and Piper's
    # onnxruntime threads are still running, and tearing them down segfaults.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)
