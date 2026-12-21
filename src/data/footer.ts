export interface FooterLink {
  label: string;
  href: string;
}

export interface FooterLinkGroup {
  title: string;
  links: FooterLink[];
}

export const footerLinkGroups: FooterLinkGroup[] = [
  {
    title: 'Company',
    links: [
      { label: 'About Us', href: '/about' },
      { label: 'Career', href: '#' },
      { label: 'Case Studies', href: '/case-study' },
      { label: 'Contact us', href: '/contact' },
    ],
  },
  {
    title: 'Support',
    links: [
      { label: 'FAQ', href: '/about#faq' },
      { label: 'Documentation', href: '/developers' },
      { label: 'Acceptable Use', href: '/acceptable-use' },
      { label: 'Anti-Spam Policy', href: '/anti-spam' },
    ],
  },
  {
    title: 'Legal Policies',
    links: [
      { label: 'Terms & Conditions', href: '/terms' },
      { label: 'Privacy Policy', href: '/privacy' },
      { label: 'Acceptable Use', href: '/acceptable-use' },
      { label: 'Anti-Spam Policy', href: '/anti-spam' },
    ],
  },
];
