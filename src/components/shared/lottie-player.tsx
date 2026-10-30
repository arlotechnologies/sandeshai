'use client';

import Lottie from 'lottie-react';
import { useEffect, useState } from 'react';

interface LottiePlayerProps {
  src: string; // URL to a .json lottie animation
  className?: string;
  loop?: boolean;
  autoplay?: boolean;
}

export default function LottiePlayer({ src, className = '', loop = true, autoplay = true }: LottiePlayerProps) {
  const [animationData, setAnimationData] = useState<object | null>(null);

  useEffect(() => {
    fetch(src)
      .then((res) => res.json())
      .then((data) => setAnimationData(data))
      .catch(() => setAnimationData(null));
  }, [src]);

  if (!animationData) return null;

  return (
    <Lottie
      animationData={animationData}
      loop={loop}
      autoplay={autoplay}
      className={className}
    />
  );
}
