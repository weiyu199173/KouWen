"use strict";

// Deliberately literal: no chat history, inference, network, regex from a
// query, cross-line match, or cross-sentence join.
const localEvidence = (() => {
  const MAX_HITS = 8;
  const STOPS = "。！？!?；;…｡．.";
  const CLOSERS = "”’」』）》】〕〉»";
  const digit = c => !!c && /[0-9０-９]/.test(c);

  function find(text, input) {
    if (!Array.isArray(input) || input.length > 3) return {matches:[],more:false,invalid:true};
    const words = [...new Set(input.map(s => typeof s === "string" ? s.trim() : "").filter(Boolean))];
    if (!words.length || words.some(s => s.length > 48 || /[\r\n]/.test(s))) {
      return {matches:[],more:false,invalid:true};
    }
    const source = text.replace(/\r\n?|[\u2028\u2029]/g, "\n");
    let start = 0, line = 1;
    const matches = [];
    function stop(i) {
      const c = source[i];
      return !!c && STOPS.includes(c) &&
        !((c === "." || c === "．") && digit(source[i-1]) && digit(source[i+1]));
    }
    function add(end) {
      // Trimming surrounding whitespace chooses a contiguous substring;
      // the evidence itself is never rewritten, normalized or generated.
      const passage = source.slice(start,end).trim();
      if (!passage || !words.every(word => passage.includes(word))) return false;
      if (matches.length === MAX_HITS) return true;
      matches.push({line,text:passage});
      return false;
    }
    for (let i=0; i<source.length; ++i) {
      if (source[i] === "\n") {
        if (add(i)) return {matches,more:true,invalid:false};
        line++;
        start=i+1;
      } else if (stop(i)) {
        let end=i+1;
        while (stop(end)) end++;
        while (end < source.length && CLOSERS.includes(source[end])) end++;
        if (add(end)) return {matches,more:true,invalid:false};
        start=end;
        i=end-1;
      }
    }
    return {matches,more:add(source.length),invalid:false};
  }
  return {find};
})();

if (typeof module === "object" && module.exports) module.exports = localEvidence;
