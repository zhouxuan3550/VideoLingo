import React from "react";
import {
  AbsoluteFill,
  Easing,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

const chartData = [
  { label: "Alpha", value: 42, color: "#f97316" },
  { label: "Beta", value: 68, color: "#fb7185" },
  { label: "Gamma", value: 54, color: "#2dd4bf" },
  { label: "Delta", value: 81, color: "#38bdf8" },
  { label: "Epsilon", value: 63, color: "#a78bfa" },
];

const maxValue = Math.max(...chartData.map((item) => item.value));

const containerStyle: React.CSSProperties = {
  background:
    "radial-gradient(circle at top, rgba(56, 189, 248, 0.20), transparent 36%), linear-gradient(180deg, #0f172a 0%, #111827 52%, #020617 100%)",
  color: "#f8fafc",
  fontFamily:
    '"SF Pro Display", "SF Pro Text", "Segoe UI", sans-serif',
};

const gridLineStyle = (top: number): React.CSSProperties => ({
  position: "absolute",
  left: 0,
  right: 0,
  top,
  borderTop: "1px solid rgba(148, 163, 184, 0.15)",
});

export const AnimatedBarChart: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const reveal = interpolate(frame, [0, 24], [0, 1], {
    easing: Easing.out(Easing.cubic),
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill style={containerStyle}>
      <div
        style={{
          flex: 1,
          padding: "56px 64px",
          display: "flex",
          flexDirection: "column",
          gap: 32,
        }}
      >
        <div
          style={{
            opacity: reveal,
            transform: `translateY(${interpolate(frame, [0, 24], [24, 0], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            })}px)`,
          }}
        >
          <div
            style={{
              fontSize: 22,
              letterSpacing: "0.24em",
              textTransform: "uppercase",
              color: "#7dd3fc",
              marginBottom: 14,
            }}
          >
            Performance Snapshot
          </div>
          <div
            style={{
              fontSize: 62,
              fontWeight: 700,
              lineHeight: 1,
            }}
          >
            Animated 5-Bar Chart
          </div>
        </div>

        <div
          style={{
            position: "relative",
            flex: 1,
            borderRadius: 32,
            padding: "36px 32px 28px",
            background: "rgba(15, 23, 42, 0.6)",
            border: "1px solid rgba(148, 163, 184, 0.14)",
            boxShadow: "0 18px 80px rgba(15, 23, 42, 0.35)",
            overflow: "hidden",
          }}
        >
          {[0, 1, 2, 3].map((index) => (
            <div key={index} style={gridLineStyle(48 + index * 120)} />
          ))}

          <div
            style={{
              position: "absolute",
              inset: 0,
              padding: "36px 32px 28px",
              display: "flex",
              alignItems: "flex-end",
              gap: 24,
            }}
          >
            {chartData.map((item, index) => {
              const progress = spring({
                frame,
                fps,
                delay: index * 6,
                config: {
                  damping: 16,
                  stiffness: 120,
                  mass: 0.9,
                },
                durationInFrames: 28,
              });

              const height = interpolate(
                progress,
                [0, 1],
                [0, (item.value / maxValue) * 360],
              );

              const labelRise = interpolate(progress, [0, 1], [18, 0]);

              return (
                <div
                  key={item.label}
                  style={{
                    flex: 1,
                    height: "100%",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "flex-end",
                    alignItems: "center",
                    gap: 16,
                  }}
                >
                  <div
                    style={{
                      fontSize: 32,
                      fontWeight: 700,
                      opacity: progress,
                      transform: `translateY(${labelRise}px)`,
                    }}
                  >
                    {item.value}
                  </div>
                  <div
                    style={{
                      width: "100%",
                      maxWidth: 160,
                      height,
                      minHeight: progress > 0 ? 8 : 0,
                      borderRadius: "22px 22px 8px 8px",
                      background: `linear-gradient(180deg, ${item.color} 0%, rgba(15, 23, 42, 0.85) 160%)`,
                      boxShadow: `0 18px 45px ${item.color}55`,
                      transformOrigin: "bottom center",
                    }}
                  />
                  <div
                    style={{
                      fontSize: 26,
                      color: "#cbd5e1",
                      opacity: reveal,
                      letterSpacing: "0.04em",
                    }}
                  >
                    {item.label}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
