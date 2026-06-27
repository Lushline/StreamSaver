import os.path

# 你的 .app 路径
application = defines.get('app', 'StreamSaver.app')
appname = os.path.basename(application)

# 从 .app 中自动提取图标作为 DMG 的图标
def icon_from_app(app_path):
    import plistlib
    plist_path = os.path.join(app_path, 'Contents', 'Info.plist')
    with open(plist_path, 'rb') as f:
        plist = plistlib.load(f)
    icon_name = plist['CFBundleIconFile']
    icon_path = os.path.join(app_path, 'Contents', 'Resources', icon_name)
    if not os.path.exists(icon_path):
        icon_path += '.icns'
    return icon_path

# ------ 基本设置 ------
format = 'UDBZ'  # 压缩格式[reference:16]
size = None      # 自动计算大小[reference:17]

# ------ 文件和链接 ------
files = [application]                        # 要包含的文件[reference:18]
symlinks = {'Applications': '/Applications'} # 创建 Applications 软链接[reference:19]

# ------ 图标设置 ------
badge_icon = icon_from_app(application)      # 将应用图标作为 DMG 的徽章[reference:20]
icon_locations = {                           # 图标在窗口中的位置[reference:21]
    appname: (140, 120),
    'Applications': (500, 120),
}

# ------ 窗口外观 ------
background = 'builtin-arrow'                 # 使用内置箭头背景[reference:22]
show_status_bar = False                      # 隐藏状态栏[reference:23]
show_tab_view = False                        # 隐藏标签视图[reference:24]
show_toolbar = False                         # 隐藏工具栏[reference:25]
window_rect = ((100, 100), (640, 280))       # 窗口位置和大小
default_view = 'icon-view'                   # 默认图标视图
icon_size = 128                              # 图标大小
text_size = 16                               # 文字大小
