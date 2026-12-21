export const difficultyName = (key:string) => ({
  foundation:"基础", applied:"进阶", stretch:"挑战", standard:"标准任务"
}[key] ?? key);

export type Observation = { key:string; url:string; date:string; level:number };
export type GrowthTrack = {
  skill:string; label:string; scenario:string; version:string; difficulty:string;
  independent:number; assisted:number; repeated:number; source:string;
  estimate:null | {
    mean:number; interval:[number,number]; timeline:Observation[];
    replay: null | {n:number; rps:number; baseline_rps:number};
  };
};
