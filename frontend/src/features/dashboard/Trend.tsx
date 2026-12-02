import { LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { init, use as registerCharts } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import { digits, formatDay } from "../../i18n/display";
import type { components } from "../../api/generated";

registerCharts([CanvasRenderer, GridComponent, TooltipComponent, LineChart]);

type DailyCount = components["schemas"]["DailyCount"];

export default function Trend({ points }: { points: DailyCount[] }) {
  const host = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const element = host.current;
    if (!element) return;
    const chart = init(element);
    chart.setOption({
      animation: !matchMedia("(prefers-reduced-motion: reduce)").matches,
      grid: { top: 20, bottom: 32, left: 36, right: 24 },
      tooltip: { trigger: "axis", renderMode: "richText" },
      xAxis: {
        type: "category",
        data: points.map((point) => formatDay(point.day)),
        boundaryGap: false,
      },
      yAxis: {
        type: "value",
        minInterval: 1,
        axisLabel: { formatter: digits },
      },
      series: [
        {
          type: "line",
          data: points.map((point) => point.count),
          symbolSize: 5,
          lineStyle: { width: 3 },
          areaStyle: { color: "rgba(0,92,112,.09)" },
        },
      ],
      color: ["#005c70"],
    });
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(element);
    return () => {
      resize.disconnect();
      chart.dispose();
    };
  }, [points]);
  return (
    <div ref={host} className="trend-chart" aria-hidden="true" dir="ltr" />
  );
}
