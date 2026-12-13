// LDVoice: Vietnamese display labels for engine voice-design tokens and
// language names that the backend sends in English. Display only; the
// underlying values stay English for the engine.
const TOKENS: Record<string, string> = {
  male: 'nam',
  female: 'nữ',
  child: 'trẻ em',
  teenager: 'thiếu niên',
  'young adult': 'thanh niên',
  'middle-aged': 'trung niên',
  elderly: 'người già',
  'very low pitch': 'giọng rất trầm',
  'low pitch': 'giọng trầm',
  'moderate pitch': 'giọng vừa',
  'high pitch': 'giọng cao',
  'very high pitch': 'giọng rất cao',
  whisper: 'thì thầm',
  'american accent': 'giọng Mỹ',
  'british accent': 'giọng Anh',
  'australian accent': 'giọng Úc',
  'canadian accent': 'giọng Canada',
  'indian accent': 'giọng Ấn Độ',
  'chinese accent': 'giọng Trung Quốc',
  'korean accent': 'giọng Hàn',
  'japanese accent': 'giọng Nhật',
  'portuguese accent': 'giọng Bồ Đào Nha',
  'russian accent': 'giọng Nga',
};

const LANGUAGES: Record<string, string> = {
  Vietnamese: 'Tiếng Việt',
  English: 'Tiếng Anh',
  Chinese: 'Tiếng Trung',
  Japanese: 'Tiếng Nhật',
  Korean: 'Tiếng Hàn',
  French: 'Tiếng Pháp',
  German: 'Tiếng Đức',
  Spanish: 'Tiếng Tây Ban Nha',
  Russian: 'Tiếng Nga',
  Thai: 'Tiếng Thái',
};

export function viInstruct(instruct: string | undefined | null): string {
  if (!instruct) return '';
  return instruct
    .split(',')
    .map((part) => {
      const token = part.trim();
      return TOKENS[token.toLowerCase()] ?? token;
    })
    .join(', ');
}

export function viLanguage(language: string | undefined | null): string {
  if (!language) return '';
  return LANGUAGES[language] ?? language;
}
