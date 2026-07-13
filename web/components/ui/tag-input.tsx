"use client";

import { useId, useState, type KeyboardEvent } from "react";

import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";

interface TagInputProps {
  id?: string;
  value: string[];
  onChange: (next: string[]) => void;
  placeholder?: string;
  disabled?: boolean;
}

/**
 * Chip-style list editor for structured brand lists (FR-BRAND-3).
 * Enter or comma adds; duplicates are rejected case-insensitively.
 */
export function TagInput({ id, value, onChange, placeholder, disabled }: TagInputProps) {
  const [draft, setDraft] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const noticeId = useId();

  const addDraft = () => {
    const entry = draft.trim().replace(/,+$/, "").trim();
    if (!entry) return;
    if (value.some((item) => item.toLowerCase() === entry.toLowerCase())) {
      setNotice(`"${entry}" is already in the list`);
      return;
    }
    onChange([...value, entry]);
    setDraft("");
    setNotice(null);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      addDraft();
    } else if (event.key === "Backspace" && draft === "" && value.length > 0) {
      onChange(value.slice(0, -1));
    }
  };

  return (
    <div className="flex flex-col gap-1.5">
      {value.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label="Current entries">
          {value.map((item) => (
            <li key={item}>
              <Badge variant="secondary" className="gap-1 pr-1">
                {item}
                <button
                  type="button"
                  aria-label={`Remove ${item}`}
                  className="rounded-sm px-1 hover:bg-muted-foreground/20"
                  disabled={disabled}
                  onClick={() => onChange(value.filter((entry) => entry !== item))}
                >
                  ×
                </button>
              </Badge>
            </li>
          ))}
        </ul>
      )}
      <Input
        id={id}
        value={draft}
        disabled={disabled}
        placeholder={placeholder ?? "Type and press Enter"}
        aria-describedby={notice ? noticeId : undefined}
        onChange={(event) => {
          setDraft(event.target.value);
          setNotice(null);
        }}
        onKeyDown={onKeyDown}
        onBlur={addDraft}
      />
      <p id={noticeId} role="status" className="min-h-4 text-xs text-muted-foreground">
        {notice}
      </p>
    </div>
  );
}
