export interface Deal {
  id: string;
  name: string;
  company: string;
  value: number;
  stage: string;
  owner: string;
  ownerAvatar: string;
  probability: number;
  closeDate: string;
  lastActivity: string;
  contactName: string;
  contactTitle: string;
}

export interface PipelineStage {
  id: string;
  label: string;
  color: string;
  bgColor: string;
  borderColor: string;
}

export const PIPELINE_STAGES: PipelineStage[] = [
  { id: 'lead', label: 'Lead', color: 'text-opai-purple', bgColor: 'bg-opai-purple/15', borderColor: 'border-opai-purple/30' },
  { id: 'qualified', label: 'Qualified', color: 'text-opai-cyan', bgColor: 'bg-opai-cyan/15', borderColor: 'border-opai-cyan/30' },
  { id: 'proposal', label: 'Proposal', color: 'text-opai-blue', bgColor: 'bg-opai-blue/15', borderColor: 'border-opai-blue/30' },
  { id: 'negotiation', label: 'Negotiation', color: 'text-opai-orange', bgColor: 'bg-opai-orange/15', borderColor: 'border-opai-orange/30' },
  { id: 'closed-won', label: 'Closed Won', color: 'text-opai-green', bgColor: 'bg-opai-green/15', borderColor: 'border-opai-green/30' },
  { id: 'closed-lost', label: 'Closed Lost', color: 'text-opai-red', bgColor: 'bg-opai-red/15', borderColor: 'border-opai-red/30' },
];

export const MOCK_DEALS: Deal[] = [];
