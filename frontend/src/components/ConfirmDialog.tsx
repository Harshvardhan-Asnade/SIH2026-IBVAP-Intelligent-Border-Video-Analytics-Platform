import React from 'react';
import { AlertTriangle, X } from 'lucide-react';

interface ConfirmDialogProps {
  isOpen: boolean;
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  isDestructive?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
  isLoading?: boolean;
}

export const ConfirmDialog: React.FC<ConfirmDialogProps> = ({
  isOpen,
  title,
  message,
  confirmText = 'Confirm',
  cancelText = 'Cancel',
  isDestructive = false,
  onConfirm,
  onCancel,
  isLoading = false,
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-xs">
      <div className="w-full max-w-md rounded-[28px] bg-white p-6 shadow-2xl border border-[#C4C8C0]/60 animate-in fade-in zoom-in-95 duration-150">
        <div className="flex items-center justify-between pb-3 border-b border-[#C4C8C0]/40">
          <div className="flex items-center gap-2.5">
            <div className={`p-2.5 rounded-2xl ${isDestructive ? 'bg-[#FFDAD6] text-[#BA1A1A]' : 'bg-[#FFDDAF] text-[#8A5700]'}`}>
              <AlertTriangle className="w-5 h-5" />
            </div>
            <h3 className="text-lg font-bold text-[#1A1C19]">{title}</h3>
          </div>
          <button
            onClick={onCancel}
            disabled={isLoading}
            className="text-[#747970] hover:text-[#1A1C19] p-1 rounded-full hover:bg-[#EEF1EC] transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <p className="mt-4 text-xs text-[#44483E] leading-relaxed">{message}</p>

        <div className="mt-6 flex justify-end gap-2.5">
          <button
            type="button"
            onClick={onCancel}
            disabled={isLoading}
            className="px-5 py-2 text-xs font-semibold text-[#44483E] border border-[#C4C8C0]/60 hover:bg-[#EEF1EC] rounded-full transition-colors disabled:opacity-50 cursor-pointer"
          >
            {cancelText}
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={isLoading}
            className={`px-5 py-2 text-xs font-semibold text-white rounded-full transition-colors disabled:opacity-50 flex items-center gap-2 shadow-xs cursor-pointer ${
              isDestructive ? 'bg-[#BA1A1A] hover:bg-[#93000A]' : 'bg-[#5F7F24] hover:bg-[#4E6B1D]'
            }`}
          >
            {isLoading && <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" />}
            {confirmText}
          </button>
        </div>
      </div>
    </div>
  );
};
