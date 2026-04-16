"use client";

import { useEffect, useState } from "react";

type SpriteSheetPlayerProps = {
  src: string;
  alt: string;
  label: string;
};

const DEFAULT_DIRECTIONS = ["down", "left", "right", "up"];

function inferDefaults(label: string) {
  const normalized = label.toLowerCase();
  let fps = 6;

  if (normalized.includes("idle")) fps = 4;
  if (normalized.includes("walk")) fps = 7;
  if (normalized.includes("attack")) fps = 9;
  if (normalized.includes("hurt")) fps = 6;

  return {
    columns: 4,
    rows: 4,
    fps,
    directions: DEFAULT_DIRECTIONS,
  };
}

type FrameTileProps = {
  src: string;
  columns: number;
  rows: number;
  row: number;
  column: number;
  aspectRatio: number;
  active?: boolean;
};

function FrameTile({
  src,
  columns,
  rows,
  row,
  column,
  aspectRatio,
  active = false,
}: FrameTileProps) {
  const x = columns <= 1 ? 0 : (column / (columns - 1)) * 100;
  const y = rows <= 1 ? 0 : (row / (rows - 1)) * 100;

  return (
    <div
      className={`frame-tile${active ? " is-active" : ""}`}
      style={{
        aspectRatio,
        backgroundImage: `url(${src})`,
        backgroundSize: `${columns * 100}% ${rows * 100}%`,
        backgroundPosition: `${x}% ${y}%`,
      }}
    />
  );
}

export function SpriteSheetPlayer({ src, alt, label }: SpriteSheetPlayerProps) {
  const defaults = inferDefaults(label);
  const [columns, setColumns] = useState(defaults.columns);
  const [rows, setRows] = useState(defaults.rows);
  const [fps, setFps] = useState(defaults.fps);
  const [selectedRow, setSelectedRow] = useState(0);
  const [currentFrame, setCurrentFrame] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [aspectRatio, setAspectRatio] = useState(1);

  useEffect(() => {
    const image = new Image();
    image.src = src;
    image.onload = () => {
      const frameWidth = image.naturalWidth / columns;
      const frameHeight = image.naturalHeight / rows;
      if (frameWidth > 0 && frameHeight > 0) {
        setAspectRatio(frameWidth / frameHeight);
      }
    };
  }, [src, columns, rows]);

  useEffect(() => {
    setCurrentFrame(0);
    setSelectedRow((value) => Math.min(value, Math.max(rows - 1, 0)));
  }, [columns, rows]);

  useEffect(() => {
    if (!playing || columns <= 1 || fps <= 0) {
      return;
    }

    const interval = window.setInterval(() => {
      setCurrentFrame((frame) => (frame + 1) % columns);
    }, Math.max(1000 / fps, 16));

    return () => window.clearInterval(interval);
  }, [playing, fps, columns]);

  const rowOptions = Array.from({ length: rows }, (_, index) => ({
    index,
    label: defaults.directions[index] ?? `row ${index + 1}`,
  }));

  return (
    <div className="sprite-tool">
      <div className="sprite-tool-header">
        <div>
          <strong>Sprite Preview</strong>
          <p className="muted small">
            切成 {columns} × {rows} 格，直接預覽目前方向的動畫。
          </p>
        </div>
        <div className="sprite-actions">
          <button
            type="button"
            className="sprite-button"
            onClick={() => setPlaying((value) => !value)}
          >
            {playing ? "Pause" : "Play"}
          </button>
          <button
            type="button"
            className="sprite-button secondary"
            onClick={() => setCurrentFrame((frame) => (frame + 1) % columns)}
          >
            Next Frame
          </button>
        </div>
      </div>

      <div className="sprite-settings">
        <label>
          Columns
          <input
            type="number"
            min={1}
            max={16}
            value={columns}
            onChange={(event) => setColumns(Math.max(1, Number(event.target.value) || 1))}
          />
        </label>
        <label>
          Rows
          <input
            type="number"
            min={1}
            max={16}
            value={rows}
            onChange={(event) => setRows(Math.max(1, Number(event.target.value) || 1))}
          />
        </label>
        <label>
          FPS
          <input
            type="range"
            min={1}
            max={16}
            value={fps}
            onChange={(event) => setFps(Number(event.target.value))}
          />
          <span>{fps}</span>
        </label>
      </div>

      <div className="direction-tabs">
        {rowOptions.map((option) => (
          <button
            key={option.index}
            type="button"
            className={`direction-tab${selectedRow === option.index ? " is-selected" : ""}`}
            onClick={() => setSelectedRow(option.index)}
          >
            {option.label}
          </button>
        ))}
      </div>

      <div className="sprite-preview-panel">
        <div className="sprite-preview-stage">
          <FrameTile
            src={src}
            columns={columns}
            rows={rows}
            row={selectedRow}
            column={currentFrame}
            aspectRatio={aspectRatio}
            active
          />
        </div>

        <div className="sprite-frames">
          {Array.from({ length: columns }, (_, columnIndex) => (
            <div key={columnIndex} className="frame-stack">
              <FrameTile
                src={src}
                columns={columns}
                rows={rows}
                row={selectedRow}
                column={columnIndex}
                aspectRatio={aspectRatio}
                active={columnIndex === currentFrame}
              />
              <span className="frame-caption">F{columnIndex + 1}</span>
            </div>
          ))}
        </div>
      </div>

      <details className="sprite-sheet-raw">
        <summary>Show full sheet</summary>
        <img className="raw-sheet-image" src={src} alt={alt} />
      </details>
    </div>
  );
}
