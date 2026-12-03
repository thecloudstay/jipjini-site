import os, shutil
st = os.path.join(os.environ['APPDATA'], r'Microsoft\Windows\Start Menu\Programs\Startup', '미술팀_관제창.bat')
shutil.copy2(r'D:\art_train\gwanje.bat', st); shutil.copy2(r'D:\art_train\gwanje.bat', r'D:\art_train\코드\도구\관제창시작.bat')
desk = os.path.join(os.environ['USERPROFILE'], 'Desktop')
if os.path.isdir(desk): shutil.copy2(r'D:\art_train\gwanje.bat', os.path.join(desk, '미술팀_관제창.bat')); print('바탕화면', desk)
print('설치 끝', os.path.exists(st))
