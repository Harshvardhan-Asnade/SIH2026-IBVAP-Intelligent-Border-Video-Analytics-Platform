import React from 'react';
import { Clock, CheckCircle2, User, ArrowUpRight, MessageSquare, Shield } from 'lucide-react';
import type { IncidentAuditLog } from '../types/officer';

interface TimelineViewProps {
  timeline: IncidentAuditLog[];
}

export const TimelineView: React.FC<TimelineViewProps> = ({ timeline }) => {
  const getActionIcon = (action: string) => {
    switch (action) {
      case 'CREATED':
        return <Shield className="w-3.5 h-3.5 text-[#5F7F24]" />;
      case 'ACKNOWLEDGE':
        return <CheckCircle2 className="w-3.5 h-3.5 text-[#386A8F]" />;
      case 'RESPOND':
        return <Clock className="w-3.5 h-3.5 text-[#8A5700]" />;
      case 'ASSIGN':
        return <User className="w-3.5 h-3.5 text-[#586249]" />;
      case 'ESCALATE':
        return <ArrowUpRight className="w-3.5 h-3.5 text-[#BA1A1A]" />;
      case 'RESOLVE':
        return <CheckCircle2 className="w-3.5 h-3.5 text-[#286B3A]" />;
      default:
        return <MessageSquare className="w-3.5 h-3.5 text-[#747970]" />;
    }
  };

  const getActionBadgeColor = (action: string) => {
    switch (action) {
      case 'CREATED':
        return 'bg-[#E4EFC8] text-[#1B260D] border-[#5F7F24]/30';
      case 'ACKNOWLEDGE':
        return 'bg-[#CCE5FF] text-[#386A8F] border-[#386A8F]/30';
      case 'RESPOND':
        return 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/30';
      case 'ASSIGN':
        return 'bg-[#DCE7C8] text-[#151E0B] border-[#586249]/30';
      case 'ESCALATE':
        return 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/30';
      case 'RESOLVE':
        return 'bg-[#ABF5B4] text-[#286B3A] border-[#286B3A]/30';
      default:
        return 'bg-[#EEF1EC] text-[#44483E] border-[#C4C8C0]/60';
    }
  };

  if (!timeline || timeline.length === 0) {
    return (
      <div className="py-6 text-center text-xs text-[#747970]">
        No audit steps recorded yet.
      </div>
    );
  }

  return (
    <div className="relative pl-6 space-y-3.5 before:absolute before:left-2.5 before:top-2 before:bottom-2 before:w-0.5 before:bg-[#C4C8C0]/60">
      {timeline.map((step) => {
        const dateObj = new Date(step.timestamp);
        const timeStr = isNaN(dateObj.getTime())
          ? step.timestamp
          : dateObj.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

        return (
          <div key={step.id} className="relative group">
            {/* Step bullet node */}
            <div className="absolute -left-6 top-1 w-5 h-5 rounded-full bg-white border-2 border-[#C4C8C0] flex items-center justify-center shadow-xs">
              {getActionIcon(step.action)}
            </div>

            <div className="bg-[#F3F5F0] border border-[#C4C8C0]/50 rounded-2xl p-3 shadow-xs hover:border-[#747970]/50 transition-colors">
              <div className="flex items-center justify-between gap-2 mb-1">
                <div className="flex items-center gap-2">
                  <span className={`text-[10px] font-semibold uppercase px-2 py-0.2 rounded-full border ${getActionBadgeColor(step.action)}`}>
                    {step.action}
                  </span>
                  <span className="text-xs font-semibold text-[#1A1C19]">
                    {step.actor_id}
                  </span>
                </div>
                <span className="text-[11px] text-[#747970]">
                  {timeStr}
                </span>
              </div>

              {step.notes && (
                <p className="text-xs text-[#44483E] mt-1 leading-relaxed">
                  {step.notes}
                </p>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
};
