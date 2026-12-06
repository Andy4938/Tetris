import pygame


class BotController:

    def __init__(self, pps):
        self.slot = 1000 / pps          # ms budget per piece
        self.queue = []                 # [(due_time_ms, input), ...] for the current piece
        self.deadline = None            # when the current piece's slot ends; None = not running

    def _stop(self):
        self.queue = []
        self.deadline = None

    def handle_event(self, event, game):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_r and game.reset_animation_done:
            game._reset()
            self._stop()

    def update(self, game):
        if game.resetting or game.locked_out:
            self._stop()
            return
        now = pygame.time.get_ticks()
        if self.deadline is None:
            self.deadline = now                      # first piece starts right away

        if not self.queue:
            inputs = game.plan_dellacherie()
            if inputs:
                # start at the previous deadline so the average pps stays exact,
                # unless we are more than a slot behind (lag spike): then start from now
                start = self.deadline if now - self.deadline < self.slot else now
                gap = self.slot / len(inputs)
                self.queue = [(start + gap * (i + 1), move) for i, move in enumerate(inputs)]
                self.deadline = start + self.slot

        while self.queue and self.queue[0][0] <= now and not game.locked_out:
            _, move = self.queue.pop(0)
            game.apply_input(move)