"use client";

/**
 * ECharts with only the chart types and components SLD draws (not all of ECharts).
 * Import it lazily (`next/dynamic`): pages without charts never download it.
 */
import {
  BarChart,
  FunnelChart,
  LineChart,
  PieChart,
  SankeyChart,
  ScatterChart,
  TreemapChart,
} from "echarts/charts";
import {
  DataZoomComponent,
  GeoComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
  VisualMapComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import { LabelLayout } from "echarts/features";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef, useState } from "react";

echarts.use([
  BarChart,
  FunnelChart,
  LineChart,
  PieChart,
  SankeyChart,
  ScatterChart,
  TreemapChart,
  DataZoomComponent,
  GeoComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
  VisualMapComponent,
  LabelLayout,
  CanvasRenderer,
]);

/** What a click on a mark carries: enough to build the card's click menu. */
export type ChartClick = {
  name?: string;
  seriesName?: string;
  dataIndex?: number;
  value?: unknown;
  clientX?: number;
  clientY?: number;
};

/** PNG of the chart at twice its size, on the given background. */
export type ChartImage = (background: string) => string;

export type ChartProps = {
  option: Record<string, unknown>;
  /** What the chart shows, for screen readers (the card also offers a table view). */
  label: string;
  height?: number;
  onClick?: (click: ChartClick) => void;
  onImage?: (image: ChartImage | null) => void;
};

export function Chart({ option, label, height = 300, onClick, onImage }: ChartProps) {
  const box = useRef<HTMLDivElement>(null);
  const [chart, setChart] = useState<echarts.ECharts | null>(null);

  useEffect(() => {
    if (!box.current) return;
    const created = echarts.init(box.current, undefined, { renderer: "canvas" });
    const resize = new ResizeObserver(() => created.resize());
    resize.observe(box.current);
    setChart(created);
    return () => {
      resize.disconnect();
      created.dispose();
      setChart(null);
    };
  }, []);

  useEffect(() => {
    chart?.setOption(option, true);
  }, [chart, option]);

  useEffect(() => {
    if (!chart || !onImage) return;
    onImage((background) =>
      chart.getDataURL({ type: "png", pixelRatio: 2, backgroundColor: background }),
    );
    return () => onImage(null);
  }, [chart, onImage]);

  useEffect(() => {
    if (!chart || !onClick) return;
    chart.on("click", (params) => {
      chart.dispatchAction({ type: "hideTip" }); // the click opens a menu over the tooltip
      const event = (params.event?.event ?? {}) as Partial<MouseEvent>;
      onClick({
        name: params.name,
        seriesName: params.seriesName,
        dataIndex: params.dataIndex,
        value: params.value,
        clientX: event.clientX,
        clientY: event.clientY,
      });
    });
    return () => {
      chart.off("click");
    };
  }, [chart, onClick]);

  return <div ref={box} role="img" aria-label={label} style={{ width: "100%", height }} />;
}

/** Geodata for `geo` components (the world map), registered once under a name. */
export const registerMap = echarts.registerMap;

/** The current value of a CSS custom property on the document (theme-aware colours). */
export function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name);
}

/** Changes whenever the theme does (toggle or system), so charts re-read their colours. */
export function useThemeVersion(): number {
  const [version, setVersion] = useState(0);
  useEffect(() => {
    const bump = () => setVersion((v) => v + 1);
    const attribute = new MutationObserver(bump);
    attribute.observe(document.documentElement, {
      attributeFilter: ["data-theme", "data-flavor", "data-branding"],
    });
    const system = window.matchMedia("(prefers-color-scheme: dark)");
    system.addEventListener("change", bump);
    return () => {
      attribute.disconnect();
      system.removeEventListener("change", bump);
    };
  }, []);
  return version;
}
