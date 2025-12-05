'use client';

import { useState, useMemo } from 'react';
import type { GameEvent } from '@/hotmob/types/GameEvent';

interface EventMapProps {
  events: GameEvent[];
  rinkWidth?: number;
  rinkHeight?: number;
  selectedPlayerId?: number | null;
}

// NHL rink dimensions in feet
const RINK_LENGTH = 200;
const RINK_WIDTH = 85;

// Event type colors
const EVENT_COLORS: Record<string, string> = {
  goal: '#ef4444', // red
  shot: '#3b82f6', // blue
  'shot-on-goal': '#3b82f6', // blue
  hit: '#eab308', // yellow
  penalty: '#f97316', // orange
  default: '#6b7280', // gray
};

export default function EventMap({
  events,
  rinkWidth = 800,
  rinkHeight = 340,
  selectedPlayerId = null,
}: EventMapProps) {
  const [selectedEvent, setSelectedEvent] = useState<GameEvent | null>(null);
  const [hoveredEvent, setHoveredEvent] = useState<GameEvent | null>(null);

  // Scale factors to convert feet to pixels
  const scaleX = rinkWidth / RINK_LENGTH;
  const scaleY = rinkHeight / RINK_WIDTH;

  // Convert coordinates from feet to pixels
  // Center is [0, 0], so we need to offset
  const convertCoords = (x: number, y: number) => {
    // X: -100 to +100 feet maps to 0 to rinkWidth pixels
    const pixelX = ((x + 100) * scaleX);
    // Y: -42.5 to +42.5 feet maps to 0 to rinkHeight pixels
    const pixelY = ((y + 42.5) * scaleY);
    return { x: pixelX, y: pixelY };
  };

  // Group events by type for legend
  const eventCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    events.forEach(event => {
      const type = event.type || 'default';
      counts[type] = (counts[type] || 0) + 1;
    });
    return counts;
  }, [events]);

  const getEventColor = (type: string) => {
    return EVENT_COLORS[type.toLowerCase()] || EVENT_COLORS.default;
  };

  return (
    <div className="w-full">
      {/* Legend */}
      <div className="mb-4 flex flex-wrap gap-4 text-sm">
        {Object.entries(eventCounts).map(([type, count]) => (
          <div key={type} className="flex items-center gap-2">
            <div
              className="w-4 h-4 rounded-full"
              style={{ backgroundColor: getEventColor(type) }}
            />
            <span className="capitalize">{type.replace('-', ' ')} ({count})</span>
          </div>
        ))}
      </div>

      {/* Rink SVG */}
      <div className="relative w-full bg-neutral-100 rounded-lg overflow-hidden border-2 border-neutral-300">
        <svg
          width="100%"
          height="100%"
          viewBox={`0 0 ${rinkWidth} ${rinkHeight}`}
          preserveAspectRatio="xMidYMid meet"
          className="w-full h-auto"
        >
          {/* Rink Background - Neutral Zone */}
          <rect
            x={rinkWidth * 0.25}
            y={0}
            width={rinkWidth * 0.5}
            height={rinkHeight}
            fill="#e5e7eb"
            opacity={0.3}
          />

          {/* Rink Outline */}
          <rect
            x={0}
            y={0}
            width={rinkWidth}
            height={rinkHeight}
            fill="none"
            stroke="#1f2937"
            strokeWidth="3"
            rx={rinkHeight * 0.15}
          />

          {/* Center Line */}
          <line
            x1={rinkWidth / 2}
            y1={0}
            x2={rinkWidth / 2}
            y2={rinkHeight}
            stroke="#1f2937"
            strokeWidth="2"
            strokeDasharray="5,5"
          />

          {/* Blue Lines (25ft from center = 25% of rink length) */}
          <line
            x1={rinkWidth * 0.25}
            y1={0}
            x2={rinkWidth * 0.25}
            y2={rinkHeight}
            stroke="#3b82f6"
            strokeWidth="3"
          />
          <line
            x1={rinkWidth * 0.75}
            y1={0}
            x2={rinkWidth * 0.75}
            y2={rinkHeight}
            stroke="#3b82f6"
            strokeWidth="3"
          />

          {/* Goal Lines (11ft from each end) */}
          <line
            x1={rinkWidth * 0.055}
            y1={0}
            x2={rinkWidth * 0.055}
            y2={rinkHeight}
            stroke="#dc2626"
            strokeWidth="2"
          />
          <line
            x1={rinkWidth * 0.945}
            y1={0}
            x2={rinkWidth * 0.945}
            y2={rinkHeight}
            stroke="#dc2626"
            strokeWidth="2"
          />

          {/* Faceoff Circles (simplified) */}
          <circle
            cx={rinkWidth / 2}
            cy={rinkHeight / 2}
            r={rinkHeight * 0.12}
            fill="none"
            stroke="#1f2937"
            strokeWidth="2"
          />

          {/* Plot Events */}
          {events.map((event) => {
            const { x, y } = convertCoords(
              event.xCoord ?? 0,
              event.yCoord ?? 0
            );
            const color = getEventColor(event.type);
            const isSelected = selectedEvent?.eventId === event.eventId;
            const isHovered = hoveredEvent?.eventId === event.eventId;
            const isForSelectedPlayer =
              selectedEvent === null && selectedPlayerId != null
                ? event.playerId === selectedPlayerId ||
                  (event as any).primaryPlayerId === selectedPlayerId
                : false;
            const isDimmed =
              selectedPlayerId != null && !isForSelectedPlayer;

            return (
              <g key={event.eventId}>
                <circle
                  cx={x}
                  cy={y}
                  r={
                    isSelected
                      ? 8
                      : isForSelectedPlayer
                      ? 7
                      : isHovered
                      ? 6
                      : 4
                  }
                  fill={color}
                  stroke={isSelected || isHovered || isForSelectedPlayer ? '#000' : '#fff'}
                  strokeWidth={isSelected || isForSelectedPlayer ? 2 : 1}
                  opacity={
                    isDimmed
                      ? 0.15
                      : isSelected
                      ? 1
                      : isHovered || isForSelectedPlayer
                      ? 0.9
                      : 0.7
                  }
                  className="cursor-pointer transition-all"
                  onClick={() => setSelectedEvent(event)}
                  onMouseEnter={() => setHoveredEvent(event)}
                  onMouseLeave={() => setHoveredEvent(null)}
                />
                {/* Tooltip on hover */}
                {isHovered && (
                  <g>
                    <rect
                      x={x + 10}
                      y={y - 30}
                      width="120"
                      height="50"
                      fill="rgba(0, 0, 0, 0.8)"
                      rx="4"
                    />
                    <text
                      x={x + 15}
                      y={y - 15}
                      fill="white"
                      fontSize="10"
                      fontWeight="bold"
                    >
                      {event.playerName || event.type}
                    </text>
                    <text
                      x={x + 15}
                      y={y - 5}
                      fill="white"
                      fontSize="9"
                    >
                      P{event.period} {event.timeInPeriod} - {event.team}
                    </text>
                  </g>
                )}
              </g>
            );
          })}
        </svg>

        {/* Event Details Panel */}
        {selectedEvent && (
          <div className="absolute top-4 right-4 bg-white p-4 rounded-lg shadow-lg border-2 border-neutral-300 max-w-xs">
            <div className="flex justify-between items-start mb-2">
              <h3 className="font-bold text-lg capitalize">
                {selectedEvent.type.replace('-', ' ')}
              </h3>
              <button
                onClick={() => setSelectedEvent(null)}
                className="text-neutral-500 hover:text-neutral-700"
              >
                ×
              </button>
            </div>
            {selectedEvent.playerName && (
              <p className="font-semibold text-neutral-800">{selectedEvent.playerName}</p>
            )}
            <p className="text-sm text-neutral-600">
              Period {selectedEvent.period} - {selectedEvent.timeInPeriod}
            </p>
            <p className="text-sm text-neutral-600">Team: {selectedEvent.team}</p>
            <p className="text-sm text-neutral-500 mt-2">
              Coordinates: ({selectedEvent.xCoord}, {selectedEvent.yCoord}) ft
            </p>
            <p className="text-sm text-neutral-500">Zone: {selectedEvent.zoneCode}</p>
          </div>
        )}
      </div>

      {/* Event Stats */}
      <div className="mt-4 text-sm text-neutral-600">
        Total events: {events.length} | 
        Goals: {eventCounts.goal || 0} | 
        Shots: {(eventCounts.shot || 0) + (eventCounts['shot-on-goal'] || 0)}
      </div>
    </div>
  );
}

