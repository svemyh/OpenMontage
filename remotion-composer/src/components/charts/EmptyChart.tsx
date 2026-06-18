import { AbsoluteFill } from "remotion";

interface EmptyChartProps {
  /** Chart type name, used in the warning + placeholder copy (e.g. "LineChart"). */
  chartType: string;
  title?: string;
  fontFamily?: string;
  textColor?: string;
  backgroundColor?: string;
}

/**
 * Visible placeholder rendered when a chart receives no usable data.
 *
 * Chart components compute their axis bounds with `Math.min(...[])` /
 * `Math.max(...[])`, which return `Infinity` / `-Infinity` on empty input and
 * cascade into `NaN` SVG coordinates — producing a silently blank frame with no
 * error. Early-returning this placeholder turns that silent failure into an
 * obvious "no data" frame plus a console warning that points at the offending
 * chart, so a malformed scene plan is easy to diagnose in a finished render.
 */
export const EmptyChart: React.FC<EmptyChartProps> = ({
  chartType,
  title,
  fontFamily = "Inter, system-ui, sans-serif",
  textColor = "#1F2937",
  backgroundColor = "#FFFFFF",
}) => {
  return (
    <AbsoluteFill
      style={{
        background: backgroundColor,
        justifyContent: "center",
        alignItems: "center",
        flexDirection: "column",
        gap: 16,
        fontFamily,
        padding: 80,
        textAlign: "center",
      }}
    >
      {title && (
        <div style={{ fontSize: 48, fontWeight: 700, color: textColor }}>
          {title}
        </div>
      )}
      <div
        style={{
          fontSize: 32,
          fontWeight: 500,
          color: textColor,
          opacity: 0.6,
        }}
      >
        No data to display
      </div>
      <div
        style={{
          fontSize: 20,
          fontWeight: 400,
          color: textColor,
          opacity: 0.4,
        }}
      >
        {chartType} received an empty dataset
      </div>
    </AbsoluteFill>
  );
};
