import React from 'react';
import type { IncidentStats } from '../types/officer';

interface KPIBannerProps {
  stats: IncidentStats | null;
  activeFilter: string;
  onFilterChange: (filter: string) => void;
}

export const KPIBanner: React.FC<KPIBannerProps> = ({ stats, activeFilter, onFilterChange }) => {
  const chips = [
    {
      id: 'CRITICAL',
      label: 'Critical',
      count: stats?.critical_count ?? 0,
      activeClass: 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A] shadow-xs font-semibold ring-2 ring-[#BA1A1A]/30',
      inactiveClass: 'bg-[#FFDAD6]/60 hover:bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/20',
      badgeClass: 'bg-[#BA1A1A] text-white',
    },
    {
      id: 'HIGH',
      label: 'High Priority',
      count: stats?.high_count ?? 0,
      activeClass: 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700] shadow-xs font-semibold ring-2 ring-[#8A5700]/30',
      inactiveClass: 'bg-[#FFDDAF]/60 hover:bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/20',
      badgeClass: 'bg-[#8A5700] text-white',
    },
    {
      id: 'RESPONDING',
      label: 'Responding',
      count: stats?.responding_count ?? 0,
      activeClass: 'bg-[#CCE5FF] text-[#386A8F] border-[#386A8F] shadow-xs font-semibold ring-2 ring-[#386A8F]/30',
      inactiveClass: 'bg-[#CCE5FF]/60 hover:bg-[#CCE5FF] text-[#386A8F] border-[#386A8F]/20',
      badgeClass: 'bg-[#386A8F] text-white',
    },
    {
      id: 'ALL',
      label: 'All Active',
      count: stats?.total_active ?? 0,
      activeClass: 'bg-[#E4EFC8] text-[#1B260D] border-[#5F7F24] shadow-xs font-semibold ring-2 ring-[#5F7F24]/30',
      inactiveClass: 'bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#44483E] border-[#C4C8C0]/60',
      badgeClass: 'bg-[#5F7F24] text-white',
    },
  ];

  return (
    <div className="flex flex-wrap items-center gap-2 px-4 pt-3.5 pb-2">
      {chips.map((chip) => {
        const isActive = activeFilter === chip.id;
        return (
          <button
            key={chip.id}
            onClick={() => onFilterChange(chip.id)}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-full border text-xs transition-all cursor-pointer ${
              isActive ? chip.activeClass : chip.inactiveClass
            }`}
          >
            <span className="font-medium text-xs">{chip.label}</span>
            <span
              className={`px-1.5 py-0.2 rounded-full text-[11px] font-bold leading-none ${chip.badgeClass}`}
            >
              {chip.count}
            </span>
          </button>
        );
      })}
    </div>
  );
};
