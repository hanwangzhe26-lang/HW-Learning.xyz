import { fileURLToPath, URL } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import Vue from '@vitejs/plugin-vue'
import VueJsx from '@vitejs/plugin-vue-jsx'
import UnoCSS from 'unocss/vite'
import { createSvgIconsPlugin } from 'vite-plugin-svg-icons'
import VueI18nPlugin from '@intlify/unplugin-vue-i18n/vite'
import DefineOptions from 'unplugin-vue-define-options/vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')

  return {
    base: env.VITE_BASE_PATH || '/',
    plugins: [
      Vue(),
      VueJsx(),
      UnoCSS(),
      VueI18nPlugin({
        runtimeOnly: true,
        compositionOnly: true,
        include: [fileURLToPath(new URL('./src/locales/**', import.meta.url))]
      }),
      createSvgIconsPlugin({
        iconDirs: [fileURLToPath(new URL('./src/assets/svgs', import.meta.url))],
        symbolId: 'icon-[dir]-[name]',
        svgoOptions: true
      }),
      DefineOptions()
    ],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
        '@hw/shared': fileURLToPath(new URL('../packages/shared/src', import.meta.url))
      }
    },
    css: {
      preprocessorOptions: {
        less: {
          javascriptEnabled: true,
          additionalData: '@import (reference) "@/styles/variables.module.less";'
        }
      }
    },
    server: {
      host: '127.0.0.1',
      port: 5174,
      strictPort: true,
      proxy: {
        '/api': {
          target: env.VITE_API_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: false,
          configure: (proxy: any) => {
            if (env.VITE_API_ORIGIN) {
              proxy.on('proxyReq', (proxyReq: any) => {
                proxyReq.setHeader('Origin', env.VITE_API_ORIGIN)
              })
            }
          }
        }
      }
    },
    build: {
      outDir: env.VITE_OUT_DIR || 'dist',
      sourcemap: false,
      chunkSizeWarningLimit: 1600
    }
  }
})
