import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'org.annamai.app',
  appName: 'Annam AI',
  webDir: 'dist',
  server: {
    androidScheme: 'https',
  },
};

export default config;
