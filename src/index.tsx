import React, { useEffect, useMemo, useState } from "react";
import {
  ButtonItem,
  Dropdown,
  PanelSection,
  PanelSectionRow,
  SliderField,
  ToggleField,
  gamepadDialogClasses,
  staticClasses
} from "@decky/ui";
import { callable, definePlugin, toaster } from "@decky/api";
import { FaChartLine } from "react-icons/fa";

type StatOption = { key: string; label: string };
type Profile = {
  enabled: boolean;
  layout: "horizontal" | "vertical";
  position: string;
  font_size: number;
  background_alpha: number;
  selected: string[];
};

type PluginState = {
  ok?: boolean;
  error?: unknown;
  profile: Profile;
  stats: StatOption[];
  config_path: string;
  launch_option: string;
  note: string;
  last_error?: unknown;
  log_path?: string;
};

const getState = callable<[], PluginState>("get_state");
const saveProfile = callable<[profile: Profile], unknown>("save_profile");
const resetProfile = callable<[], unknown>("reset_profile");
const installDefault = callable<[], unknown>("install_as_default_mangohud_config");

const POSITIONS = [
  { data: "top-left", label: "Top left" },
  { data: "top-center", label: "Top center" },
  { data: "top-right", label: "Top right" },
  { data: "middle-left", label: "Middle left" },
  { data: "middle-right", label: "Middle right" },
  { data: "bottom-left", label: "Bottom left" },
  { data: "bottom-center", label: "Bottom center" },
  { data: "bottom-right", label: "Bottom right" }
];

const LAYOUTS = [
  { data: "horizontal", label: "Horizontal" },
  { data: "vertical", label: "Vertical" }
];

function errorToString(error: unknown): string {
  if (error == null) return "Unknown error";
  if (typeof error === "string") return error;
  if (error instanceof Error) return error.stack || error.message || String(error);
  if (typeof error === "object") {
    const anyError = error as any;
    if (typeof anyError.error === "string") return anyError.error;
    if (typeof anyError.message === "string") return anyError.message;
    if (typeof anyError.detail === "string") return anyError.detail;
    try { return JSON.stringify(error, null, 2); } catch { return String(error); }
  }
  return String(error);
}

function toast(title: string, body: string) {
  const trimmed = body.length > 900 ? `${body.slice(0, 900)}…` : body;
  toaster.toast({ title, body: trimmed });
}

function moveItem(items: string[], from: number, to: number): string[] {
  const next = [...items];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
}

function Content() {
  const [state, setState] = useState<PluginState | null>(null);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const selectedLabels = useMemo(() => {
    const map = new Map((state?.stats ?? []).map((s) => [s.key, s.label]));
    return (state?.profile.selected ?? []).map((key) => ({ key, label: map.get(key) ?? key }));
  }, [state]);

  async function refresh() {
    try {
      const next = await getState();
      if ((next as any)?.ok === false) {
        const msg = errorToString((next as any).error ?? next);
        setLoadError(msg);
        toast("Overlay Editor backend error", msg);
        return;
      }
      setLoadError(null);
      setState(next);
      if ((next as any)?.last_error) {
        toast("Overlay Editor last backend error", errorToString((next as any).last_error));
      }
    } catch (e) {
      const msg = errorToString(e);
      setLoadError(msg);
      toast("Overlay Editor backend error", msg);
    }
  }

  async function save(profile: Profile) {
    if (!state) return;
    setSaving(true);
    setState({ ...state, profile });
    try {
      await saveProfile(profile);
      await refresh();
    } catch (e) {
      const msg = errorToString(e);
      setLoadError(msg);
      toast("Overlay Editor save error", msg);
    } finally {
      setSaving(false);
    }
  }

  function updateProfile(partial: Partial<Profile>) {
    if (!state) return;
    void save({ ...state.profile, ...partial });
  }

  useEffect(() => {
    void refresh();
  }, []);

  if (!state) {
    return (
      <PanelSection title="Overlay Editor">
        <PanelSectionRow>Loading…</PanelSectionRow>
        {loadError ? (
          <PanelSectionRow>
            <div style={{ fontSize: "12px", whiteSpace: "pre-wrap", color: "#ffb3b3" }}>{loadError}</div>
          </PanelSectionRow>
        ) : null}
      </PanelSection>
    );
  }

  const profile = state.profile;

  return (
    <>
      <PanelSection title="Custom Performance Overlay">
        <ToggleField
          label="Generate overlay config"
          checked={profile.enabled}
          onChange={(enabled: boolean) => updateProfile({ enabled })}
        />

        <PanelSectionRow>
          <Dropdown
            rgOptions={LAYOUTS}
            selectedOption={profile.layout}
            onChange={(opt: any) => updateProfile({ layout: opt.data as Profile["layout"] })}
          />
        </PanelSectionRow>

        <PanelSectionRow>
          <Dropdown
            rgOptions={POSITIONS}
            selectedOption={profile.position}
            onChange={(opt: any) => updateProfile({ position: String(opt.data) })}
          />
        </PanelSectionRow>

        <SliderField
          label="Font size"
          value={profile.font_size}
          min={10}
          max={32}
          step={1}
          onChange={(font_size: number) => updateProfile({ font_size })}
        />

        <SliderField
          label="Background opacity"
          value={profile.background_alpha}
          min={0}
          max={1}
          step={0.05}
          onChange={(background_alpha: number) => updateProfile({ background_alpha })}
        />
      </PanelSection>

      <PanelSection title="Stats and Order">
        {(state.stats ?? []).map((stat) => {
          const checked = profile.selected.includes(stat.key);
          return (
            <ToggleField
              key={stat.key}
              label={stat.label}
              checked={checked}
              onChange={(enabled: boolean) => {
                const selected = enabled
                  ? [...profile.selected, stat.key]
                  : profile.selected.filter((x) => x !== stat.key);
                updateProfile({ selected });
              }}
            />
          );
        })}
      </PanelSection>

      <PanelSection title="Current Order">
        {selectedLabels.length === 0 ? (
          <PanelSectionRow>No stats selected.</PanelSectionRow>
        ) : (
          selectedLabels.map((stat, idx) => (
            <PanelSectionRow key={stat.key}>
              <div style={{ display: "flex", alignItems: "center", width: "100%", gap: "8px" }}>
                <div style={{ flex: 1 }}>{idx + 1}. {stat.label}</div>
                <button
                  className={gamepadDialogClasses.Button}
                  disabled={saving || idx === 0}
                  onClick={() => updateProfile({ selected: moveItem(profile.selected, idx, idx - 1) })}
                >
                  ↑
                </button>
                <button
                  className={gamepadDialogClasses.Button}
                  disabled={saving || idx === selectedLabels.length - 1}
                  onClick={() => updateProfile({ selected: moveItem(profile.selected, idx, idx + 1) })}
                >
                  ↓
                </button>
              </div>
            </PanelSectionRow>
          ))
        )}
      </PanelSection>

      <PanelSection title="Apply">
        <PanelSectionRow>
          <div style={{ fontSize: "12px", opacity: 0.85 }}>Config path: {state.config_path}</div>
        </PanelSectionRow>
        <PanelSectionRow>
          <div style={{ fontSize: "12px", opacity: 0.85 }}>Launch option: {state.launch_option}</div>
        </PanelSectionRow>
        <ButtonItem
          layout="below"
          onClick={async () => {
            try {
              await installDefault();
              toast("Overlay Editor", "Copied to MangoHud.conf");
            } catch (e) {
              toast("Overlay Editor install error", errorToString(e));
            }
          }}
        >
          Also install as default MangoHud.conf
        </ButtonItem>
        <ButtonItem
          layout="below"
          onClick={async () => {
            try {
              await resetProfile();
              toast("Overlay Editor", "Reset profile");
              await refresh();
            } catch (e) {
              toast("Overlay Editor reset error", errorToString(e));
            }
          }}
        >
          Reset profile
        </ButtonItem>
        <PanelSectionRow>
          <div style={{ fontSize: "12px", opacity: 0.75 }}>{state.note}</div>
        </PanelSectionRow>
        {state.last_error ? (
          <PanelSectionRow>
            <div style={{ fontSize: "12px", whiteSpace: "pre-wrap", color: "#ffb3b3" }}>Last backend error: {errorToString(state.last_error)}</div>
          </PanelSectionRow>
        ) : null}
        {state.log_path ? (
          <PanelSectionRow>
            <div style={{ fontSize: "12px", opacity: 0.75 }}>Backend log: {state.log_path}</div>
          </PanelSectionRow>
        ) : null}
      </PanelSection>
    </>
  );
}

export default definePlugin(() => ({
  name: "Overlay Editor",
  titleView: <div className={staticClasses.Title}>Overlay Editor</div>,
  content: <Content />,
  icon: <FaChartLine />,
  onDismount() {}
}));
