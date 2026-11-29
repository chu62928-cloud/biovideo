from manim import *
from math import cos, sin


class OxygenDiffusion(Scene):
    def construct(self):
        oxygen = "#F5C542"
        disc_x = -2.85
        sphere_x = 2.85
        profile = [
            [-2.06, 0, 0], [-1.8, .67, 0], [-1.22, .83, 0], [-.57, .44, 0],
            [0, .32, 0], [.57, .44, 0], [1.22, .83, 0], [1.8, .67, 0],
            [2.06, 0, 0], [1.8, -.67, 0], [1.22, -.83, 0], [.57, -.44, 0],
            [0, -.32, 0], [-.57, -.44, 0], [-1.22, -.83, 0], [-1.8, -.67, 0],
            [-2.06, 0, 0],
        ]
        disc = VMobject().set_points_smoothly(profile).shift([disc_x, 0, 0])
        disc.set_fill("#A54359", opacity=.38).set_stroke("#F88996", width=6)
        sphere = Circle(radius=1.32).move_to([sphere_x, 0, 0])
        sphere.set_fill("#57A8C0", opacity=.28).set_stroke("#9ADCEC", width=6)
        left = Text("Biconcave Disk", font_size=41, color=WHITE).move_to([disc_x, -2.1, 0])
        right = Text("Sphere", font_size=41, color=WHITE).move_to([sphere_x, -2.1, 0])
        legend = Text("O₂", font_size=35, color=WHITE).move_to([.24, 2.55, 0])
        legend_dot = Dot(point=[-.34, 2.55, 0], radius=.10, color=oxygen)
        self.add(disc, sphere, left, right, legend, legend_dot)

        paths = []
        for index, x in enumerate([-1.8, -1.45, -1.03, -.55, -.1, .36, .85, 1.25, 1.7, -.75, .55, 1.23, -1.63]):
            half = 1 if index % 2 == 0 else -1
            start = [disc_x + x, half * (1.12 + (index % 3) * .14), 0]
            stop = [disc_x + x * .96, half * .12, 0]
            particle = Dot(point=start, radius=.086, color=oxygen)
            self.add(particle)
            paths.append(particle.animate.move_to(stop))

        comparison = []
        for index, angle in enumerate([.15, 1.22, 2.31, 3.33, 4.38, 5.47]):
            start_r = 1.67 + (index % 2) * .12
            end_r = .95 - (index % 3) * .12
            start = [sphere_x + start_r * cos(angle), start_r * sin(angle), 0]
            stop = [sphere_x + end_r * cos(angle), end_r * sin(angle), 0]
            particle = Dot(point=start, radius=.086, color=oxygen)
            self.add(particle)
            comparison.append(particle.animate.move_to(stop))

        self.wait(.55)
        self.play(LaggedStart(*paths, lag_ratio=.16),
                  LaggedStart(*comparison, lag_ratio=.36), run_time=4.6)
        self.wait(.85)
