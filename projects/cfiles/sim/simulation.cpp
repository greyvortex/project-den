/*
 * physics_sim.cpp
 * Raylib Physics Simulation Template
 *
 * Build (Linux/macOS):
 *   g++ physics_sim.cpp -o physics_sim -lraylib -lm -lpthread -ldl -std=c++17
 *
 * Build (Windows, MinGW):
 *   g++ physics_sim.cpp -o physics_sim.exe -lraylib -lopengl32 -lgdi32 -lwinmm -std=c++17
 *
 * Install raylib:
 *   Ubuntu  : sudo apt install libraylib-dev
 *   macOS   : brew install raylib
 *   Windows : https://github.com/raysan5/raylib/releases
 */

#include "raylib.h"
#include "raymath.h"   // Vector3 math helpers (included with raylib)

#include <vector>
#include <cmath>
#include <string>

// ─────────────────────────────────────────────
//  Constants
// ─────────────────────────────────────────────
constexpr int   SCREEN_W    = 1280;
constexpr int   SCREEN_H    = 720;
constexpr float GRAVITY     = -9.81f;
constexpr float FLOOR_Y     = 0.0f;        // world-space floor height
constexpr float RESTITUTION = 0.6f;        // bounciness  [0 = no bounce, 1 = perfect]
constexpr float DAMPING     = 0.99f;       // velocity damping per frame

// ─────────────────────────────────────────────
//  Rigid Body (sphere)
// ─────────────────────────────────────────────
struct RigidBody {
    Vector3 position;
    Vector3 velocity;
    float   radius;
    float   mass;
    Color   color;

    RigidBody(Vector3 pos, Vector3 vel, float r, float m, Color c)
        : position(pos), velocity(vel), radius(r), mass(m), color(c) {}

    void Update(float dt) {
        // Euler integration
        velocity.y += GRAVITY * dt;
        velocity    = Vector3Scale(velocity, DAMPING);

        position.x += velocity.x * dt;
        position.y += velocity.y * dt;
        position.z += velocity.z * dt;

        // Floor collision
        if (position.y - radius <= FLOOR_Y) {
            position.y  = FLOOR_Y + radius;
            velocity.y  = -velocity.y * RESTITUTION;
            velocity.x *= RESTITUTION;   // friction on floor
            velocity.z *= RESTITUTION;
        }
    }

    void Draw() const {
        DrawSphere(position, radius, color);
        DrawSphereWires(position, radius, 8, 8, ColorAlpha(WHITE, 0.25f));
    }
};

// ─────────────────────────────────────────────
//  Helpers
// ─────────────────────────────────────────────

// Spawn a ball at a random position above the floor
RigidBody SpawnBall() {
    Vector3 pos = {
        (float)GetRandomValue(-8, 8),
        (float)GetRandomValue(4,  12),
        (float)GetRandomValue(-8, 8)
    };
    Vector3 vel = {
        (float)GetRandomValue(-5, 5),
        (float)GetRandomValue(-2, 2),
        (float)GetRandomValue(-5, 5)
    };
    float r = (float)GetRandomValue(2, 6) * 0.1f;  // 0.2 – 0.6
    Color c = { (unsigned char)GetRandomValue(80,255),
                (unsigned char)GetRandomValue(80,255),
                (unsigned char)GetRandomValue(80,255), 255 };
    return RigidBody(pos, vel, r, 1.0f, c);
}

// Draw a simple grid on the floor plane
void DrawFloorGrid(int slices, float spacing) {
    for (int i = -slices; i <= slices; i++) {
        float f = (float)i * spacing;
        float e = (float)slices * spacing;
        DrawLine3D({f, FLOOR_Y, -e}, {f, FLOOR_Y,  e}, DARKGRAY);
        DrawLine3D({-e, FLOOR_Y, f}, { e, FLOOR_Y, f}, DARKGRAY);
    }
}

// ─────────────────────────────────────────────
//  Main
// ─────────────────────────────────────────────
int main() {
    // ── Window ────────────────────────────────
    InitWindow(SCREEN_W, SCREEN_H, "Physics Simulation — Raylib Template");
    SetTargetFPS(60);

    // ── Camera ────────────────────────────────
    Camera3D camera = {};
    camera.position   = { 15.0f, 10.0f, 15.0f };   // eye
    camera.target     = {  0.0f,  2.0f,  0.0f };   // look-at
    camera.up         = {  0.0f,  1.0f,  0.0f };   // world up
    camera.fovy       = 60.0f;
    camera.projection = CAMERA_PERSPECTIVE;

    // ── Scene objects ─────────────────────────
    std::vector<RigidBody> bodies;
    bodies.reserve(64);

    // Spawn a few balls to start
    for (int i = 0; i < 5; i++)
        bodies.push_back(SpawnBall());

    bool  paused    = false;
    float simSpeed  = 1.0f;   // time-scale multiplier

    // ── Main loop ─────────────────────────────
    while (!WindowShouldClose()) {

        // ── Input ─────────────────────────────
        // Orbit camera with right-mouse drag; zoom with scroll
        UpdateCamera(&camera, CAMERA_ORBITAL);

        // Space → toggle pause
        if (IsKeyPressed(KEY_SPACE))      paused = !paused;

        // R → reset scene
        if (IsKeyPressed(KEY_R)) {
            bodies.clear();
            for (int i = 0; i < 5; i++) bodies.push_back(SpawnBall());
        }

        // Left-click → spawn a new ball
        if (IsMouseButtonPressed(MOUSE_BUTTON_LEFT))
            bodies.push_back(SpawnBall());

        // +/- → change simulation speed
        if (IsKeyPressed(KEY_EQUAL))  simSpeed = Clamp(simSpeed * 1.25f, 0.1f, 4.0f);
        if (IsKeyPressed(KEY_MINUS))  simSpeed = Clamp(simSpeed * 0.80f, 0.1f, 4.0f);

        // ── Physics update ─────────────────────
        if (!paused) {
            float dt = GetFrameTime() * simSpeed;

            for (auto& b : bodies)
                b.Update(dt);

            // Simple sphere–sphere collision response
            for (size_t i = 0; i < bodies.size(); i++) {
                for (size_t j = i + 1; j < bodies.size(); j++) {
                    Vector3 delta = Vector3Subtract(bodies[j].position,
                                                    bodies[i].position);
                    float dist  = Vector3Length(delta);
                    float minD  = bodies[i].radius + bodies[j].radius;

                    if (dist < minD && dist > 0.0001f) {
                        // Push apart
                        Vector3 normal = Vector3Scale(delta, 1.0f / dist);
                        float   overlap = minD - dist;
                        bodies[i].position = Vector3Subtract(bodies[i].position,
                            Vector3Scale(normal, overlap * 0.5f));
                        bodies[j].position = Vector3Add(bodies[j].position,
                            Vector3Scale(normal, overlap * 0.5f));

                        // Reflect velocities along collision normal
                        Vector3 relVel = Vector3Subtract(bodies[j].velocity,
                                                         bodies[i].velocity);
                        float   vDot   = Vector3DotProduct(relVel, normal);
                        if (vDot < 0.0f) {
                            float   impulse = -(1.0f + RESTITUTION) * vDot
                                              / (1.0f / bodies[i].mass
                                               + 1.0f / bodies[j].mass);
                            bodies[i].velocity = Vector3Subtract(bodies[i].velocity,
                                Vector3Scale(normal, impulse / bodies[i].mass));
                            bodies[j].velocity = Vector3Add(bodies[j].velocity,
                                Vector3Scale(normal, impulse / bodies[j].mass));
                        }
                    }
                }
            }
        }

        // ── Render ─────────────────────────────
        BeginDrawing();
            ClearBackground(Color{18, 18, 28, 255});   // dark background

            BeginMode3D(camera);

                // Floor grid
                DrawFloorGrid(20, 1.0f);

                // Floor plane (subtle, semi-transparent)
                DrawPlane({0, FLOOR_Y, 0}, {40, 40}, ColorAlpha(DARKBLUE, 0.35f));

                // Physics bodies
                for (const auto& b : bodies)
                    b.Draw();

                // World origin axes (X=red, Y=green, Z=blue)
                DrawLine3D({0,0,0}, {2,0,0}, RED);
                DrawLine3D({0,0,0}, {0,2,0}, GREEN);
                DrawLine3D({0,0,0}, {0,0,2}, BLUE);

            EndMode3D();

            // ── HUD ───────────────────────────
            DrawFPS(12, 12);

            DrawText(TextFormat("Bodies : %d",  (int)bodies.size()),  12, 36, 18, LIGHTGRAY);
            DrawText(TextFormat("Speed  : %.2f×", simSpeed),           12, 58, 18, LIGHTGRAY);
            DrawText(paused ? "PAUSED" : "RUNNING",                    12, 80, 18,
                     paused ? ORANGE : GREEN);

            // Controls legend (bottom-left)
            int ly = SCREEN_H - 130;
            DrawText("[ SPACE ]  Pause / Resume",    12, ly,      16, GRAY);
            DrawText("[ R ]      Reset scene",        12, ly + 20, 16, GRAY);
            DrawText("[ LMB ]    Spawn ball",          12, ly + 40, 16, GRAY);
            DrawText("[ +/- ]    Sim speed",           12, ly + 60, 16, GRAY);
            DrawText("[ RMB drag / scroll ]  Camera", 12, ly + 80, 16, GRAY);
            DrawText("[ ESC ]    Quit",                12, ly +100, 16, GRAY);

        EndDrawing();
    }

    CloseWindow();
    return 0;
}