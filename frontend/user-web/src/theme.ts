import type { GlobalThemeOverrides } from 'naive-ui'

export const themeOverrides: GlobalThemeOverrides = {
  common: {
    primaryColor: '#0071e3',
    primaryColorHover: '#0077ed',
    primaryColorPressed: '#0066cc',
    primaryColorSuppl: '#0071e3',
    infoColor: '#0071e3',
    successColor: '#0071e3',
    warningColor: '#ff9f0a',
    errorColor: '#ff3b30',
    textColorBase: '#1d1d1f',
    textColor1: '#1d1d1f',
    textColor2: '#6e6e73',
    textColor3: '#86868b',
    borderColor: '#d2d2d7',
    dividerColor: '#e8e8ed',
    borderRadius: '12px',
    borderRadiusSmall: '8px',
    fontFamily:
      '-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif',
    fontSize: '15px',
    fontSizeSmall: '13px',
    heightMedium: '40px',
    heightLarge: '46px'
  },
  Button: {
    borderRadiusMedium: '10px',
    borderRadiusLarge: '12px',
    fontWeight: '600',
    paddingMedium: '0 18px',
    paddingLarge: '0 24px'
  },
  Card: {
    borderRadius: '16px',
    borderColor: '#d2d2d7',
    paddingMedium: '20px',
    paddingLarge: '28px'
  },
  Input: {
    borderRadius: '10px',
    border: '1px solid #d2d2d7',
    borderHover: '1px solid #c7c7cc',
    borderFocus: '1px solid #0071e3'
  },
  Tag: {
    borderRadius: '999px'
  },
  Menu: {
    itemBorderRadius: '10px'
  },
  Dialog: {
    borderRadius: '16px'
  },
  Message: {
    borderRadius: '12px'
  }
}
