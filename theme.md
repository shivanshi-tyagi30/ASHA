# ASHA — Website and Mobile Theme Contract

Status: required for every screen, component, animation, and interaction in the ASHA website and future mobile app.

## Direction and source

ASHA is being built for the Wispr hackathon as a mobile-first website, followed by a mobile app. Its visual direction must remain aligned with Wispr Flow: warm, calm, minimal, approachable, and polished. Use generous space, warm paper-like surfaces, strong typography, restrained purple accents, and simple controls.

This document defines ASHA's implementation tokens. They are project choices inspired by Wispr Flow, **not verified official Wispr brand tokens**. The Wispr Flow website (https://wisprflow.ai/) could not be inspected during preparation because access returned HTTP 403. When official brand assets or reference screenshots are supplied, reconcile this document with those references before changing the implementation. Do not present ASHA as an official Wispr product or reuse Wispr logos without authorization.

ASHA is voice-first business intelligence for home-based entrepreneurs. Its primary interaction is speaking, with Hindi, English and Hinglish guidance. Keep the presentation calm, warm and familiar, with concise everyday language.

## Non-negotiable rules

- Use the tokens in this file across onboarding, navigation, forms, dialogs, empty states, and loading and error states.
- Ship a consistent light theme first. Do not introduce dark screens or an independent dark palette without updating this contract.
- Keep backgrounds warm and typography dark. Purple is an accent for actions, focus, and selection; it must not dominate every surface.
- Use one primary action per screen or modal. Keep secondary actions visually quieter.
- Avoid neon colors, rainbow gradients, glass effects, heavy shadows, busy textures, and decorative dashboard styling.
- Do not invent screen-specific colors, font families, spacing scales, or button styles. Extend this document first when a new token is necessary.
- Preserve ASHA's name and identity. Visual alignment with Wispr Flow does not mean copying its wordmark, illustrations, or marketing content.

## Website-first delivery

Build responsive web layouts first and preserve the same design language when packaging or adapting ASHA for mobile. Support touch, keyboard, and pointer input; essential actions must never depend on hover. Use browser history correctly and retain visible keyboard focus. Respect safe-area insets and the mobile keyboard, avoid horizontal overflow, and keep fixed controls clear of content. The eventual app packaging approach remains open until the base stack and required native features are known.

## Color tokens

These hex values are the fixed ASHA palette until this contract is revised.

| Token | Value | Use |
| --- | --- | --- |
| `color.background` | `#F7F5F0` | Default screen background; warm paper |
| `color.surface` | `#FFFEFA` | Cards, sheets, inputs, elevated content |
| `color.surfaceMuted` | `#EFECE5` | Quiet groups, disabled backgrounds |
| `color.textPrimary` | `#242321` | Titles, body text, important icons |
| `color.textSecondary` | `#625E58` | Supporting text and field hints |
| `color.textDisabled` | `#76716A` | Disabled content only |
| `color.border` | `#DED9CF` | Decorative separators and card outlines |
| `color.controlBorder` | `#817A70` | Input or control outlines needed for identification |
| `color.accent` | `#6B4EFF` | Primary buttons, selected controls, focus |
| `color.accentPressed` | `#5439D6` | Pressed primary action |
| `color.accentSubtle` | `#EEE9FF` | Selected item and accent container backgrounds |
| `color.onAccent` | `#FFFFFF` | Text and icons on solid accent |
| `color.success` | `#286346` | Success text and icons |
| `color.successSubtle` | `#E7F1E9` | Success containers |
| `color.warning` | `#805500` | Warning text and icons |
| `color.warningSubtle` | `#FFF1D6` | Warning containers |
| `color.error` | `#AD3434` | Error text and icons |
| `color.errorSubtle` | `#FBEAEA` | Error containers |
| `color.scrim` | `rgba(36,35,33,0.32)` | Background behind modal sheets |

Do not use decorative `color.border` as the sole visible boundary of an input. Use `color.controlBorder` where the boundary identifies an interactive control. Use semantic colors only for their stated meanings, accompanied by a label or icon.

## Typography

- Use **Inter** for UI text when a properly licensed font asset is available. Until then, use the platform system sans serif consistently (SF Pro on iOS; Roboto on Android). Do not fetch fonts at runtime.
- Use **Georgia**, or the platform serif fallback, only for a short welcome or editorial hero heading. Functional screen titles and all controls remain sans serif. Do not mix multiple decorative fonts.
- Use sentence case. Avoid all-caps navigation, widely spaced labels, and long italic passages.
- Support system text scaling. Sizes below are logical units at the default accessibility setting, not fixed device pixels.

| Role | Size / line height | Weight |
| --- | --- | --- |
| Welcome hero | 36 / 44 | Regular serif |
| Screen title | 28 / 36 | 600 |
| Section title | 20 / 28 | 600 |
| Body | 16 / 24 | 400 |
| Button or field label | 16 / 24 | 600 |
| Supporting text | 14 / 20 | 400 |
| Caption | 12 / 16 | 500 |

Use captions for supplementary information only. Keep actionable text at least 14 logical units. Allow text to wrap and controls to grow; never truncate essential instructions or primary actions.

## Layout, spacing, and shape

- For the website, interpret layout dimensions as CSS pixels and express typography in rem with browser zoom support. For native interfaces, use points on iOS, dp on Android, or the framework equivalent.
- Spacing scale: **4, 8, 12, 16, 24, 32, 48, 64**. Use 24 for default horizontal screen padding; use 16 on compact layouts when needed.
- Default section gap: 32. Card padding: 20, an explicit component exception to the spacing scale. Related controls: 12–16 apart.
- Respect top and bottom safe areas, keyboards, and gesture regions. Scroll when content or text scaling requires it.
- Prefer one content column. On tablets, center content within a 560-unit maximum width unless a product requirement warrants a different layout.
- Corner radii: inputs and standard buttons **14**; cards **20**; bottom sheets **28** at the top; chips and compact floating controls **999**.
- Prefer borders and surface contrast over shadows. If elevation is necessary, use one subtle shadow: black at 6% opacity, offset 0/4, blur 16; use the nearest platform equivalent.
- Avoid placing every paragraph in a card. Use whitespace to establish hierarchy.

## Component contract

### Buttons

- Primary: solid `accent`, `onAccent` label, minimum height 52, horizontal padding 24, radius 14.
- Secondary: `surface`, `textPrimary`, 1-unit `controlBorder`, same sizing as primary.
- Tertiary: text-only `textPrimary`; use `accent` when it represents a link.
- Disabled: `surfaceMuted` with `textDisabled`; remove elevation and prevent interaction. Do not communicate state through opacity alone.
- Loading: preserve width and action label context, show an accessible progress indicator, and prevent duplicate submission.
- Icon-only controls require accessible names and a minimum 48-by-48 touch target.

### Inputs

- Use a persistent label above the field; placeholders are examples, never the only label.
- Minimum height 52; radius 14; `surface` fill; 1-unit `controlBorder`.
- Focus: 2-unit `accent` outline without shifting the layout.
- Error: `error` outline plus an explanatory message below. Preserve entered content.
- Use native keyboard types, autofill, and keyboard avoidance where appropriate.

### Cards and sheets

- Cards use `surface`, radius 20, and an optional 1-unit decorative border.
- Bottom sheets use `surface`, top radius 28, a clear title, and a visible dismissal method when dismissal is allowed.
- Avoid nested cards and stacked shadows. Destructive actions must be explicitly named.

### Navigation

- Use native navigation conventions with a quiet warm background.
- If top-level destinations justify bottom tabs, use at most five. Label each icon; selected items use `accent`, others use `textSecondary`.
- Do not choose the app's navigation structure before its features are defined.

### Voice interaction, if included

- Make the microphone control the clear primary action on a voice-focused screen. Use a circular accent button with a simple microphone icon. The Home microphone is the dominant 144–160 CSS-pixel action, with a soft accent ring and “Boliye / बोलिए / Speak” label. The conversation composer retains its 64-unit microphone.
- Distinguish idle, listening, processing, completed, and error with explicit text and accessible announcements; never rely only on animation or color.
- Use a restrained waveform or pulse only during active capture. Keep stop/cancel discoverable, and clearly state when recording is active.
- Preserve transcripts through recoverable errors. Request microphone permission in context with a short explanation.
- Respect reduced motion. Do not use continuous decorative movement or promise transcription behavior before it is implemented.

## Icons and illustration

- Use one outline icon family with approximately 1.75–2-unit strokes and a default 24-unit size. Match visual weight across screens.
- Use illustrations sparingly: simple organic shapes or line artwork in the approved palette. Do not add unrelated emoji or stock illustrations as core navigation.

## Motion and interaction feel — required

ASHA must feel cohesive with Wispr Flow in use, as well as in static screenshots. Aim for calm, fluid, responsive interactions: subtle feedback, smooth transitions, quiet loading states, and restrained voice animation where voice features exist. Apply this requirement throughout the website and retain it in the future mobile app.

The specifications below are ASHA defaults inspired by that direction, not measured Wispr Flow animation values. Reference screenshots and recordings should guide refinement when available. Do not claim an exact interaction match until it has been compared with an actual reference.

### Shared motion tokens

| Token | Value | Use |
| --- | --- | --- |
| `motion.feedback` | 120 ms | Button press, hover, focus color changes |
| `motion.state` | 180 ms | Small state changes and content crossfades |
| `motion.transition` | 240 ms | Page entrances, sheets, dialogs |
| `motion.easeOut` | `cubic-bezier(0.22, 1, 0.36, 1)` | Entrances and position changes |
| `motion.easeStandard` | `cubic-bezier(0.4, 0, 0.2, 1)` | Feedback and crossfades |
| `motion.distanceSmall` | 8 units | Content entrance translation |
| `motion.pressScale` | 0.98 | Subtle press compression, where appropriate |

### Required behavior

- Buttons acknowledge presses immediately with the declared pressed color and optional subtle compression. Restore smoothly on release; never delay the action to wait for animation.
- Hover feedback is quiet and available only to devices that support hover. Touch and keyboard users receive equally clear feedback.
- Page content can enter with a short opacity transition and at most 8 units of vertical movement. Avoid elaborate exit sequences, whole-page zooming, or animating every child separately. Preserve expected browser navigation and scroll behavior.
- Sheets slide smoothly from their edge while the scrim fades. Dialogs use a restrained fade. Keep focus management, dismissal, and background interaction correct throughout the transition.
- Loading indicators are compact and calm. Preserve control dimensions and reserve content space to avoid jumps; show honest progress or status instead of fabricated completion percentages.
- Empty, success, and error states use the same timing and visual language. Announce meaningful updates accessibly without stealing focus.
- If voice capture exists, transition smoothly between idle, listening, processing, and completed states. Waveforms reflect actual capture activity; processing must have a visibly distinct status. Do not simulate a listening waveform while the microphone is inactive.
- Keep scrolling native and responsive. Do not use scroll hijacking, automatic parallax, bouncing, overshoot, looping decorative pulses, or excessive stagger effects.
- Prefer opacity and transform animations. Avoid `transition: all`, layout-shifting size animation, and animation that blocks input. Stop active loops when the related operation ends or the component is hidden.
- Respect `prefers-reduced-motion` on the web and equivalent native settings: remove translation, scaling, and waveforms; use static states or immediate updates while preserving recording, loading, and error information.

Centralize motion tokens alongside the color and typography tokens. Use reusable interaction components so new screens inherit the same feel. No screen may introduce its own animation style without updating this contract.

## Voice and copy

Write calm, direct, human sentences. Prefer short labels such as “Continue,” “Try again,” or “Start recording” when they accurately describe the action. State errors plainly and provide a useful next step. Avoid technical jargon, exaggerated promises, and unsupported claims about privacy or AI capabilities.

## Accessibility is part of the theme

- Meet WCAG AA contrast: at least 4.5:1 for normal text, 3:1 for large text, and 3:1 for essential control boundaries and meaningful graphics.
- Validate actual foreground/background combinations; token membership alone does not guarantee compliant contrast.
- Minimum touch target: 48 by 48 logical units. Separate nearby targets adequately.
- Support screen readers, meaningful focus order, system font scaling, reduced motion, and platform accessibility settings.
- Pair every status color with text or another recognizable indicator. Keep focus visible wherever keyboard or assistive navigation is supported.

## Implementation and review gate

Centralize these values in a single theme module when the app framework is chosen. Components must consume semantic tokens instead of scattering literal colors and dimensions through screens. Keep this file and the implementation in sync. New screens must use the existing components before introducing variants.

Before accepting any UI change, verify:

- [ ] Warm background, dark typography, and restrained purple accents match this contract.
- [ ] All colors, text styles, spacing, and shapes use the declared tokens or explicit component exceptions.
- [ ] Primary, secondary, pressed, disabled, loading, focus, and error states are consistent where applicable.
- [ ] Safe areas, keyboard behavior, compact devices, and enlarged text are handled.
- [ ] Contrast, touch targets, screen-reader labels, and reduced motion are checked.
- [ ] Transitions, button feedback, sheets, loading states, and any voice animation follow the shared motion tokens.
- [ ] The website works with touch, keyboard, and pointer input, without hover-only actions or scroll hijacking.
- [ ] Where Wispr Flow interaction references are available, compare the implemented behavior and document any remaining differences.
- [ ] No feature, branding asset, or claim was invented to fill missing product details.

Any deliberate visual deviation requires an explicit update to this document before implementation. Until official references are supplied, follow this ASHA contract consistently and retain the distinction between an inspired theme and official Wispr specifications.

## Home and spoken workflow refinement

The updated home dashboard is intentionally simpler: one main circular Speak action for both recording work and asking about the business, two essential totals, and at most three urgent jobs. Keep detailed finance and analytics on their existing pages. No professional accounting jargon or technical provider badges in the main welcome. Retain the existing warm paper, purple accent, typography and reduced-motion support. Other pages retain their established widths and grids.

A person should be able to tap Speak once, dictate several details, answer a missing-detail question, and say yes to save. Read back customer details, price, address and measurements before committing. Pause must stop audio and listening. Recognition errors must not create retry loops or save uncertain transcripts. Typing and tap controls are fallbacks, not compulsory steps. Provider diagnostics belong under optional voice settings, with honest connection status.
