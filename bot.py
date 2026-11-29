import pygame


class BotController:
    """Plays a Game at a fixed pieces-per-second by calling game.place_dellacherie()."""
    MAX_PER_FRAME = 1          # one piece per frame: a lag spike must not make the bot drop a burst of pieces

    def __init__(self, pps):
        self.interval = 1000 / pps          # ms between placements
        self.next_time = None               # None = not running (countdown, game over)

    def handle_event(self, event, game):
        # the bot ignores the keyboard, but still resets together with the human
        if event.type == pygame.KEYDOWN and event.key == pygame.K_r and game.reset_animation_done:
            game._reset()
            self.next_time = None

    def update(self, game):
        if game.resetting or game.locked_out:
            self.next_time = None
            return
        now = pygame.time.get_ticks()
        if self.next_time is None:
            self.next_time = now + self.interval
        placed = 0
        while now >= self.next_time and placed < self.MAX_PER_FRAME and not game.locked_out:
            game.place_dellacherie()
            self.next_time += self.interval
            placed += 1
        if now - self.next_time > self.interval:    # still far behind: skip ahead instead of catching up
            self.next_time = now + self.interval