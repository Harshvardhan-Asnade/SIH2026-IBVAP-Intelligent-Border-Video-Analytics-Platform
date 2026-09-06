import React, { useState, useEffect } from 'react';
import { EyeOff, RefreshCw, Loader2 } from 'lucide-react';

interface EvidenceViewerProps {
  evidenceUrl?: string | null;
  title: string;
  plateNumber?: string | null;
  confidence?: number | null;
}

export const EvidenceViewer: React.FC<EvidenceViewerProps> = ({
  evidenceUrl,
  title,
  plateNumber,
  confidence,
}) => {
  const [imgError, setImgError] = useState(false);
  const [loading, setLoading] = useState(true);
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    setImgError(false);
    setLoading(true);
  }, [evidenceUrl, retryKey]);

  const handleRetry = () => {
    setRetryKey((k) => k + 1);
  };

  const resolvedUrl = evidenceUrl
    ? retryKey > 0
      ? `${evidenceUrl}${evidenceUrl.includes('?') ? '&' : '?'}retry=${retryKey}`
      : evidenceUrl
    : null;

  return (
    <div className="relative w-full rounded-2xl overflow-hidden bg-[#F3F5F0] border border-[#C4C8C0]/60 shadow-xs">
      {resolvedUrl && !imgError ? (
        <div className="relative aspect-video w-full bg-[#1A1C19] flex items-center justify-center overflow-hidden">
          {loading && (
            <div className="absolute inset-0 z-10 flex flex-col items-center justify-center bg-white/80 backdrop-blur-xs text-[#44483E]">
              <Loader2 className="w-6 h-6 text-[#5F7F24] animate-spin mb-2" />
              <p className="text-xs font-medium">Loading evidence snapshot...</p>
            </div>
          )}

          <img
            key={resolvedUrl}
            src={resolvedUrl}
            alt={title}
            onLoad={() => setLoading(false)}
            onError={() => {
              setLoading(false);
              setImgError(true);
            }}
            className={`w-full h-full object-contain transition-opacity duration-200 ${
              loading ? 'opacity-0' : 'opacity-100'
            }`}
          />

          {/* Minimal metadata overlay */}
          {confidence !== undefined && confidence !== null && (
            <div className="absolute top-3 right-3 bg-white/90 backdrop-blur-xs px-2.5 py-0.5 rounded-full text-[11px] font-semibold text-[#286B3A] border border-[#286B3A]/25 shadow-xs">
              Confidence: {(confidence * 100).toFixed(0)}%
            </div>
          )}

          {plateNumber && (
            <div className="absolute bottom-3 left-3 bg-white/95 px-3 py-1 rounded-lg text-xs font-bold text-[#1A1C19] border border-[#747970] shadow-sm tracking-wider">
              PLATE: {plateNumber}
            </div>
          )}
        </div>
      ) : (
        <div className="aspect-video w-full flex flex-col items-center justify-center p-8 text-[#747970] bg-[#EEF1EC]">
          <div className="w-12 h-12 rounded-full bg-white flex items-center justify-center text-[#747970] shadow-xs mb-2.5 border border-[#C4C8C0]/50">
            <EyeOff className="w-6 h-6" />
          </div>
          <p className="text-sm font-semibold text-[#1A1C19]">Evidence Frame Pending</p>
          <p className="text-xs text-[#44483E] mt-0.5 max-w-xs text-center">
            {plateNumber
              ? `Logged License Plate: ${plateNumber}`
              : 'Perception event recorded in surveillance logs.'}
          </p>
          {evidenceUrl && imgError && (
            <button
              onClick={handleRetry}
              className="mt-3.5 inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-semibold bg-white hover:bg-[#F8F9F6] text-[#1A1C19] border border-[#C4C8C0] transition-colors cursor-pointer shadow-xs"
            >
              <RefreshCw className="w-3.5 h-3.5 text-[#5F7F24]" />
              <span>Retry Load</span>
            </button>
          )}
        </div>
      )}
    </div>
  );
};
