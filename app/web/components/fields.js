// The fields of the collection form: option buttons, the frame picking of a
// video, the image filters' switches. The choices come from the server once the page loads (setChoices).
const choices = { rates: [], rate: null, filters: [] };  // frame rates offered, the default one; image filters [key, label]

export const setChoices = ({ per_second, default_per_second, filters }) => Object.assign(choices, { rates: per_second, rate: default_per_second, filters });

export function radios(legend, name, options, checked) {
  // A group of option buttons. An option is a value shown as it is, or [value, label], or [value, label, true] for
  // one that is coming later (shown, not choosable).
  return `<fieldset><legend>${legend}</legend>${options.map(o => {
    const [value, label, later] = Array.isArray(o) ? o : [o, o];
    return `<label class="radio${later ? " muted" : ""}"${later ? ` title="Coming later"` : ""}><input type="radio" name="${name}"
      value="${value}"${value === checked ? " checked" : ""}${later ? " disabled" : ""}> ${label}</label>`;
  }).join("")}</fieldset>`;
}

export function picking(current = choices.rate) {
  // A video's frame picking: the way frames are picked (only a fixed rate today), and the rate.
  return radios("Picking method", "picking", [["rate", "Fixed rate"], ["scene", "A few per scene (later)", true]], "rate") +
    radios("Frames per second of video", "per_second", choices.rates, current);
}

export function filters(on = {}) {
  // One on/off switch per image filter, on unless on says off ({"blur": false}).
  return `<fieldset><legend>Filters</legend>${choices.filters.map(([key, label]) =>
    `<label class="toggle"><span>${label}</span><input type="checkbox" name="filter.${key}" ${on[key] === false ? "" : "checked"}></label>`).join("")}</fieldset>`;
}

export const filtersOn = form => Object.fromEntries(choices.filters.map(([k]) => [k, form[`filter.${k}`].checked]));  // the switches

export function setRadio(form, name, value) {
  // Pick the option of a group that has this value; none when no option does.
  form.querySelectorAll(`[name="${name}"]`).forEach(el => { el.checked = el.value === String(value); });
}

export const setFilters = (form, on) => choices.filters.forEach(([k]) => { form[`filter.${k}`].checked = on[k]; });
