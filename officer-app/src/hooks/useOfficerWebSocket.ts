import { useEffect, useRef, useState, useCallback } from 'react';
import type { OfficerIncident } from '../types/officer';
import { playTacticalSiren } from '../utils/audioAlert';

interface UseOfficerWebSocketProps {
  enabled?: boolean;
  soundEnabled?: boolean;
  onNewIncident?: (incident: OfficerIncident) => void;
  onIncidentUpdated?: (incident: OfficerIncident) => void;
}

export const useOfficerWebSocket = ({
  enabled = true,
  soundEnabled = true,
  onNewIncident,
  onIncidentUpdated,
}: UseOfficerWebSocketProps) => {
  const [isConnected, setIsConnected] = useState(false);
  const [lastMessageTime, setLastMessageTime] = useState<Date | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<number | null>(null);
  const pingIntervalRef = useRef<number | null>(null);
  const lastSyncTimestampRef = useRef<string>(new Date().toISOString());

  const connect = useCallback(() => {
    if (!enabled) return;

    // Resolve protocol and host
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.host;
    const wsUrl = `${protocol}//${host}/api/v1/officer/ws`;

    try {
      const ws = new WebSocket(wsUrl);
      socketRef.current = ws;

      ws.onopen = () => {
        setIsConnected(true);
        console.log('[Sentinel WS] Connected to officer incident stream');

        // Request synchronization of any incidents created during disconnect
        if (lastSyncTimestampRef.current) {
          ws.send(JSON.stringify({
            type: 'sync',
            since: lastSyncTimestampRef.current,
          }));
        }

        // Start ping heartbeat every 20 seconds
        if (pingIntervalRef.current) clearInterval(pingIntervalRef.current);
        pingIntervalRef.current = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: 'ping' }));
          }
        }, 20000);
      };

      ws.onmessage = (event) => {
        setLastMessageTime(new Date());
        try {
          const msg = JSON.parse(event.data);

          if (msg.type === 'new_incident') {
            const inc: OfficerIncident = msg.incident;
            lastSyncTimestampRef.current = inc.timestamp || new Date().toISOString();

            if (soundEnabled) {
              if (inc.severity === 'CRITICAL' || inc.severity === 'HIGH') {
                playTacticalSiren(inc.severity);
              } else {
                playTacticalSiren('MEDIUM');
              }
            }

            onNewIncident?.(inc);
          } else if (msg.type === 'incident_updated') {
            const inc: OfficerIncident = msg.incident;
            onIncidentUpdated?.(inc);
          } else if (msg.type === 'sync_response') {
            console.log(`[Sentinel WS] Synchronized ${msg.incidents?.length || 0} missed incidents`);
            if (Array.isArray(msg.incidents)) {
              msg.incidents.forEach((inc: OfficerIncident) => {
                onIncidentUpdated?.(inc);
              });
            }
          }
        } catch (err) {
          console.error('[Sentinel WS] Message parse error:', err);
        }
      };

      ws.onclose = () => {
        setIsConnected(false);
        if (pingIntervalRef.current) clearInterval(pingIntervalRef.current);
        console.warn('[Sentinel WS] Disconnected. Reconnecting in 3s...');
        reconnectTimeoutRef.current = window.setTimeout(connect, 3000);
      };

      ws.onerror = (err) => {
        console.error('[Sentinel WS] Socket error:', err);
        ws.close();
      };
    } catch (err) {
      console.error('[Sentinel WS] Connection error:', err);
      reconnectTimeoutRef.current = window.setTimeout(connect, 4000);
    }
  }, [enabled, soundEnabled, onNewIncident, onIncidentUpdated]);

  useEffect(() => {
    connect();

    return () => {
      if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current);
      if (pingIntervalRef.current) clearInterval(pingIntervalRef.current);
      if (socketRef.current) {
        socketRef.current.close();
      }
    };
  }, [connect]);

  return { isConnected, lastMessageTime };
};
