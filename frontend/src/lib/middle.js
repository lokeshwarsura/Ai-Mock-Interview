/** The middle value of a list. One odd reading doesn't move it, unlike an average. */
export const middle = (values) => [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)]
