// 医療費シミュレーターの計算（Vue に依存しない）。build_pages.py が __IRYO_MODEL__ の位置に差し込み、test/test_iryo_model.py が node で動かす。
const YEN_PER_CHO = 1e12;
const PEOPLE_PER_MAN = 1e4;
const CHILD_COPAY = 0.25;
const ALL_THREE = 0.3;
const AGE70_NOW = 0.2;

const DEFAULTS = { y2040: false, workPct: 0, companyPct: 0, richLine: 2000, richRate: 0, finTax: 0, finIns: 0, koki: 'now', age70all3: false, noKogaku: false, noChild: false, tenWari: false };
const COPAY_KEYS = ['koki', 'age70all3', 'noKogaku', 'noChild'];

// set: 押したときの値。同じつまみを使うボタンどうしは 1 つしか選べない。clears のつまみは押したときに元に戻す
// group: 画面でまとめて並べる組（PRESET_GROUPS の key）
const PRESET_GROUPS = [
  { key: 'pay', label: '保険料や税金を変える' },
  { key: 'copay', label: '病院の窓口で払う額を変える' },
  { key: 'extreme', label: '思い切った案' },
];
const PRESETS = [
  { key: 'workHalf', group: 'pay', label: '現役世代の保険料を半分に', set: { workPct: -50, companyPct: -50 } },
  { key: 'company2', group: 'pay', label: '会社の負担だけ 2 倍に', set: { companyPct: 100 } },
  { key: 'rich', group: 'pay', label: '年収 2000 万円超に +10%', set: { richLine: 2000, richRate: 10 } },
  { key: 'rich1000', group: 'pay', label: '年収 1000 万円超に +10%', set: { richLine: 1000, richRate: 10 } },
  { key: 'finIns', group: 'pay', label: '株の利益に保険料 5%', set: { finIns: 5 } },
  { key: 'finTax', group: 'pay', label: '株の利益の税を +10%', set: { finTax: 10 } },
  { key: 'line', group: 'copay', label: '75 歳以上の 3 割の線を下げる', set: { koki: 'lower' }, clears: ['tenWari'] },
  { key: 'all3', group: 'copay', label: '70 歳以上はみんな 3 割', set: { koki: 'all3', age70all3: true }, clears: ['tenWari'] },
  { key: 'kogaku', group: 'copay', label: '高額療養費をなくす', set: { noKogaku: true }, clears: ['tenWari'] },
  { key: 'child', group: 'copay', label: '子どもの医療費助成をやめる', set: { noChild: true }, clears: ['tenWari'] },
  { key: 'work2', group: 'extreme', label: '現役世代の保険料を 2 倍に！！', set: { workPct: 100, companyPct: 100 } },
  { key: 'ten', group: 'extreme', label: '医療費 10 割負担！！', set: { tenWari: true }, clears: COPAY_KEYS },
];

const fmtInt = n => Math.round(n).toLocaleString('ja-JP');
const fmtCho = n => (Math.abs(n) < 9.95 ? n.toFixed(1) : fmtInt(n));
const fmtMan = yen => {
  const man = yen / 1e4;
  if (man < 1) return fmtInt(Math.round(yen / 100) * 100);
  if (man < 10) return man.toFixed(1) + '万';
  if (man < 10000) return fmtInt(man) + '万';
  return (man / 10000).toFixed(1) + '億';
};
const signed = n => (n > 0 ? '+' : '') + n;
const MINUS = '−';
const sign = n => (n > 0 ? '+' : n < 0 ? MINUS : '');
const fmtSigned = n => sign(Math.round(n * 10) / 10) + fmtCho(Math.abs(n));
const fmtSignedMan = yen => sign(Math.round(yen)) + fmtMan(Math.abs(yen));
const sum = parts => parts.reduce((t, p) => t + p.cho, 0);
const perPerson = (cho, peopleMan) => fmtMan(Math.abs(cho) * YEN_PER_CHO / (peopleMan * PEOPLE_PER_MAN));

const baseOf = data => Object.fromEntries(data.sources.map(p => [p.key, p.cho]));
const totalOf = data => sum(data.uses);
const peopleOf = (data, when) => Object.entries(data.future.people_man).filter(([k]) => k !== 'age85').reduce((t, [, p]) => t + p[when], 0);

// 2040 年: 年齢ごとの 1 人あたり医療費は今のまま、人の数だけ変える。保険料と働く人は 15〜64 歳の人数に、窓口負担と高額療養費は医療費の総額に合わせる。税金は今のまま
function scenarioOf(data, s) {
  if (!s.y2040) return data;
  const f = data.future;
  const grow = key => f.people_man[key].future / f.people_man[key].now;
  const costGrow = sum(f.uses) / totalOf(data);
  const m = data.medical;
  const paid = data.sources.filter(p => p.key !== 'debt').map(p => ({ ...p,
    cho: p.key.startsWith('premium') ? p.cho * grow('age15') : p.key === 'patient' ? p.cho * costGrow : p.cho }));
  return { ...data, year: f.year, uses: f.uses,
    sources: [...paid, { key: 'debt', label: '借金（次の世代へ）', cho: sum(f.uses) - sum(paid) }],
    medical: { ...m,
      age75_cho: m.age75_cho * grow('age75'), age75_people_man: m.age75_people_man * grow('age75'),
      age70to74_cho: m.age70to74_cho * grow('age65'), age70to74_people_man: m.age70to74_people_man * grow('age65'),
      child_cho: m.child_cho * grow('age0'), child_people_man: m.child_people_man * grow('age0'),
      kogaku_cho: m.kogaku_cho * costGrow, kogaku_cases_man: m.kogaku_cases_man * costGrow },
    workers_man: data.workers_man * grow('age15'),
    population_man: peopleOf(data, 'future') };
}

const kokiRates = shares => ({
  all1: 0.1,
  now: (0.3 * shares['30'] + 0.2 * shares['20'] + 0.1 * shares['10']) / 100,
  lower: (0.3 * (shares['30'] + shares['20']) + 0.1 * shares['10']) / 100,
  all3: ALL_THREE,
});

// 窓口負担が増える分（プラス）。医療費の総額は変えず、保険と税金の分から家計に移る
function copayEffects(data, s) {
  const m = data.medical;
  const base = baseOf(data);
  const rate = kokiRates(m.koki_shares);
  if (s.tenWari) {
    const cho = totalOf(data) - base.patient;
    return [{ key: 'ten', label: '医療費 10 割負担', cho,
      who: `保険と税金が払っていた ${fmtCho(cho)}兆円を、病院にかかった人が払う。国民 1 人あたり平均 年 ${perPerson(cho, data.population_man)}円、75 歳以上は 1 人平均 年 ${perPerson(m.age75_cho * (1 - rate.now * m.cap_factor), m.age75_people_man)}円。保険料と税金は今のまま集めるので、医療に使っていた分があまる。` }];
  }
  const list = [];
  const koki = (rate[s.koki] - rate.now) * m.age75_cho * m.cap_factor;
  if (koki) list.push({ key: 'koki', label: '75 歳以上の窓口負担', cho: koki,
    who: `75 歳以上 ${fmtInt(m.age75_people_man)}万人の窓口負担が、1 人平均 年 ${perPerson(koki, m.age75_people_man)}円 ${koki > 0 ? '増える' : '減る'}。` });
  if (s.age70all3) {
    const cho = (ALL_THREE - AGE70_NOW) * m.age70to74_cho * m.cap_factor;
    list.push({ key: 'age70', label: '70〜74 歳もみんな 3 割', cho, who: `70〜74 歳 ${fmtInt(m.age70to74_people_man)}万人の窓口負担が、1 人平均 年 ${perPerson(cho, m.age70to74_people_man)}円 増える。` });
  }
  if (s.noKogaku) list.push({ key: 'kogaku', label: '高額療養費をなくす', cho: m.kogaku_cho,
    who: `大きな病気やけがの人に集中。上限を超えて払う額は、1 か月 1 件あたり平均 ${perPerson(m.kogaku_cho, m.kogaku_cases_man)}円（年 ${fmtInt(m.kogaku_cases_man)}万件）。` });
  if (s.noChild) {
    const cho = m.child_cho * CHILD_COPAY;
    list.push({ key: 'child', label: '子どもの医療費助成をやめる', cho, who: `0〜14 歳 ${fmtInt(m.child_people_man)}万人の家庭が、1 人平均 年 ${perPerson(cho, m.child_people_man)}円 払う。` });
  }
  return list;
}

function moneyEffects(data, s) {
  const base = baseOf(data);
  const list = [];
  if (s.workPct) {
    const cho = base.premium_worker * s.workPct / 100;
    list.push({ key: 'work', source: 'premium', label: `本人の医療保険料 ${signed(s.workPct)}%`, cho,
      who: `働く人 ${fmtInt(data.workers_man)}万人で割ると、1 人あたり 年 ${perPerson(cho, data.workers_man)}円 ${cho > 0 ? '多く' : '少なく'}払う。` });
  }
  if (s.companyPct) {
    const cho = base.premium_company * s.companyPct / 100;
    list.push({ key: 'company', source: 'premium', label: `会社の医療保険料 ${signed(s.companyPct)}%`, cho,
      who: `会社が、働く人 1 人あたり 年 ${perPerson(cho, data.workers_man)}円 ${cho > 0 ? '多く' : '少なく'}払う。` });
  }
  if (s.richRate) {
    const b = data.salary.find(x => x.line_man === s.richLine);
    const cho = b.above_cho * s.richRate / 100;
    list.push({ key: 'rich', source: 'rich', label: `給料 ${fmtInt(b.line_man)}万円超の部分に +${s.richRate}%`, cho,
      who: `対象は ${fmtMan(b.people_man * PEOPLE_PER_MAN)}人だけ。1 人あたり 年 ${perPerson(cho, b.people_man)}円 多く払う。` });
  }
  if (s.finTax || s.finIns) {
    const cho = data.finance_cho * (s.finTax + s.finIns) / 100;
    list.push({ key: 'finance', source: 'finance', label: '株の利益への税と保険料', cho,
      who: `配当と売却益 約 ${fmtCho(data.finance_cho)}兆円の ${s.finTax + s.finIns}%。株や投資信託を持つ人が払う（NISA は別）。` });
  }
  return list;
}

function effectsOf(data, s) {
  const d = scenarioOf(data, s);
  return moneyEffects(d, s).concat(copayEffects(d, s).map(e => ({ ...e, source: 'patient' })));
}

function paidPartsOf(data, s) {
  const base = baseOf(scenarioOf(data, s));
  const effects = effectsOf(data, s);
  const added = source => effects.filter(e => e.source === source).reduce((t, e) => t + e.cho, 0);
  return [
    { key: 'premium_worker', label: '保険料（本人）', cho: base.premium_worker * (1 + s.workPct / 100) },
    { key: 'premium_company', label: '保険料（会社）', cho: base.premium_company * (1 + s.companyPct / 100) },
    { key: 'tax', label: '税金', cho: base.tax },
    { key: 'patient', label: '窓口負担など', cho: base.patient + added('patient') },
    { key: 'rich', label: '高い給料への税', cho: added('rich') },
    { key: 'finance', label: '株の利益から', cho: added('finance') },
  ].filter(p => p.cho > 0);
}

// 医療のお金の収支。マイナスは借金（次の世代へ）、プラスはあまり
function balanceOf(data, s) {
  return sum(paidPartsOf(data, s)) - totalOf(scenarioOf(data, s));
}

// ボタンを押したら収支がいくら変わるか（押してあるボタンなら、戻したときの変わり方）
function presetDelta(data, s, p) {
  const next = { ...s };
  togglePresetIn(next, p);
  return balanceOf(data, next) - balanceOf(data, s);
}

// 同じつまみを使うボタンの組。ボタンはその組のつまみ全部が自分の値のときだけ選ばれている
function presetKeys(p, presets = PRESETS) {
  const own = Object.keys(p.set);
  const keys = new Set(own);
  presets.filter(q => Object.keys(q.set).some(k => own.includes(k))).forEach(q => Object.keys(q.set).forEach(k => keys.add(k)));
  return [...keys];
}

function isPresetActive(s, p, presets = PRESETS) {
  const want = { ...DEFAULTS, ...p.set };
  return presetKeys(p, presets).every(k => s[k] === want[k]);
}

function togglePresetIn(s, p, presets = PRESETS) {
  const keys = presetKeys(p, presets);
  const active = isPresetActive(s, p, presets);
  keys.forEach(k => { s[k] = DEFAULTS[k]; });
  if (active) return;
  (p.clears || []).forEach(k => { s[k] = DEFAULTS[k]; });
  Object.assign(s, p.set);
}

if (typeof module !== 'undefined') {
  module.exports = { DEFAULTS, PRESETS, PRESET_GROUPS, scenarioOf, presetDelta, effectsOf, paidPartsOf, balanceOf, isPresetActive, togglePresetIn, presetKeys, kokiRates, fmtSigned, fmtCho };
}
