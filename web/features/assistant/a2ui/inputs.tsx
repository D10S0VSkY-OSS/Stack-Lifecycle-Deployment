"use client";

import {
  ButtonApi,
  CheckBoxApi,
  ChoicePickerApi,
  DateTimeInputApi,
  SliderApi,
  TextFieldApi,
} from "@a2ui/web_core/catalogs/basic/v1";
import { createComponentImplementation } from "@a2ui/react";
import { Button, Input, Label, type ButtonVariant } from "@sld/ui";
import { createContext, useContext, useId, type ReactNode } from "react";
import styles from "./a2ui.module.css";

/** A label tied to its control by id, plus the first validation error. */
function Field(props: { label: string; error?: string; children: (id: string) => ReactNode }) {
  const id = useId();
  return (
    <div className={styles.field}>
      <Label htmlFor={id}>{props.label}</Label>
      {props.children(id)}
      {props.error && (
        <span role="alert" className={styles.caption}>
          {props.error}
        </span>
      )}
    </div>
  );
}

const chipClass = (selected: boolean) => (selected ? "sld-badge" : "sld-badge sld-badge-outline");

/** True once the person answered the surface or while the assistant is still writing. */
export const SurfaceLocked = createContext(false);

/** True inside a Modal trigger: its button opens the modal and sends nothing to the assistant. */
export const InModalTrigger = createContext(false);

const BUTTONS: Record<string, ButtonVariant> = {
  primary: "primary",
  default: "secondary",
  borderless: "ghost",
};

export const A2uiButton = createComponentImplementation(ButtonApi, ({ props, buildChild }) => {
  const locked = useContext(SurfaceLocked);
  const opensModal = useContext(InModalTrigger);
  return (
    <Button
      size="small"
      variant={BUTTONS[props.variant ?? "default"]}
      disabled={(locked && !opensModal) || props.isValid === false}
      onClick={() => (opensModal ? undefined : void (props.action as (() => void) | undefined)?.())}
    >
      {buildChild(props.child)}
    </Button>
  );
});

const INPUT_TYPES: Record<string, string> = { number: "number", obscured: "password" };

export const A2uiTextField = createComponentImplementation(TextFieldApi, ({ props }) => {
  const locked = useContext(SurfaceLocked);
  const shared = {
    value: props.value ?? "",
    placeholder: props.placeholder,
    disabled: locked,
  };
  const error = props.validationErrors?.[0];
  return (
    <Field label={props.label ?? ""} error={error}>
      {(id) =>
        props.variant === "longText" ? (
          <textarea
            {...shared}
            id={id}
            className={`sld-input ${styles.textarea}`}
            onChange={(event) => props.setValue(event.target.value)}
          />
        ) : (
          <Input
            {...shared}
            id={id}
            type={INPUT_TYPES[props.variant ?? ""] ?? "text"}
            onChange={(event) => props.setValue(event.target.value)}
          />
        )
      }
    </Field>
  );
});

export const A2uiCheckBox = createComponentImplementation(CheckBoxApi, ({ props }) => {
  const locked = useContext(SurfaceLocked);
  return (
    <label className={styles.check}>
      <input
        type="checkbox"
        checked={props.value === true}
        disabled={locked}
        onChange={(event) => props.setValue(event.target.checked)}
      />
      {props.label}
    </label>
  );
});

export const A2uiChoicePicker = createComponentImplementation(ChoicePickerApi, ({ props }) => {
  const locked = useContext(SurfaceLocked);
  const multiple = props.variant === "multipleSelection";
  const chosen = new Set(props.value ?? []);
  const toggle = (value: string) => {
    if (!multiple) return props.setValue([value]);
    const next = new Set(chosen);
    if (!next.delete(value)) next.add(value);
    props.setValue([...next]);
  };
  const name = useId();
  return (
    <fieldset className={styles.choices} disabled={locked}>
      {props.label && <legend className={styles.legend}>{props.label}</legend>}
      {props.options.map((option) => (
        <label
          key={option.value}
          className={
            props.displayStyle === "chips" ? chipClass(chosen.has(option.value)) : styles.check
          }
        >
          <input
            className={props.displayStyle === "chips" ? styles.hiddenInput : undefined}
            type={multiple ? "checkbox" : "radio"}
            name={name}
            checked={chosen.has(option.value)}
            onChange={() => toggle(option.value)}
          />
          {option.label}
        </label>
      ))}
    </fieldset>
  );
});

export const A2uiSlider = createComponentImplementation(SliderApi, ({ props }) => {
  const locked = useContext(SurfaceLocked);
  const min = props.min ?? 0;
  const step = props.steps ? (props.max - min) / props.steps : "any";
  return (
    <Field label={`${props.label ?? ""} ${props.value ?? min}`.trim()}>
      {(id) => (
        <Input
          id={id}
          className={styles.slider}
          type="range"
          min={min}
          max={props.max}
          step={step}
          value={props.value ?? min}
          disabled={locked}
          onChange={(event) => props.setValue(Number(event.target.value))}
        />
      )}
    </Field>
  );
});

function dateType(date: boolean, time: boolean): string {
  if (date && time) return "datetime-local";
  return time ? "time" : "date";
}

export const A2uiDateTimeInput = createComponentImplementation(DateTimeInputApi, ({ props }) => {
  const locked = useContext(SurfaceLocked);
  return (
    <Field label={props.label ?? ""}>
      {(id) => (
        <Input
          id={id}
          type={dateType(props.enableDate !== false, props.enableTime === true)}
          value={props.value ?? ""}
          min={props.min}
          max={props.max}
          disabled={locked}
          onChange={(event) => props.setValue(event.target.value)}
        />
      )}
    </Field>
  );
});
