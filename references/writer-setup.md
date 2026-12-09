# 没有桌面 Word 时，安装 Writer 并导出报告

本说明适用于 Windows x64。已有桌面 Word 时，先打开一次，确认已激活并能新建文档。两阶段的 report 命令默认调用这套 Word。网页 Word 无法提供本地 COM 接口。生成 DOCX 使用包内 Python，更新目录、分页和导出 PDF 使用 Word 或 Writer。

## 安装 LibreOffice Writer

1. 打开官网下载页，选择 Windows（64-bit / x86_64），下载 LibreOffice 主安装程序（.msi）。Writer 是套件中的文字处理程序。离线电脑可先在联网电脑下载，再将 MSI 复制过去。[LibreOffice 官方下载](https://www.libreoffice.org/download/download-libreoffice/)
2. 双击 MSI，依次选择“下一步”“典型安装”“安装”“完成”。如选自定义安装，请保留 Writer。系统提示管理员权限时，由有权限的人员安装。文件关联可沿用本机设置。[官方 Windows 安装说明](https://www.libreoffice.org/installation-instructions/)
3. 从开始菜单打开 LibreOffice Writer，新建并关闭一个空白文档。在 PowerShell 中运行以下命令，默认位置安装成功时，第一行显示 True，第二行打印版本。

~~~powershell
Test-Path "$env:ProgramFiles\LibreOffice\program\soffice.exe"
& "$env:ProgramFiles\LibreOffice\program\soffice.com" --version
~~~

若装在其他目录，在**运行报告的同一个 PowerShell 窗口**指定实际路径。例如安装在 D 盘时可执行下列命令，确认结果为 True。

~~~powershell
$env:GEO_SOFFICE = 'D:\LibreOffice\program\soffice.exe'
Test-Path $env:GEO_SOFFICE
~~~

## 用项目报告验证

在所用技能目录内。先运行 doctor，确认 LibreOffice 一栏显示实际程序位置，再将 work/site01 换成已经编好正文并登记来源的项目目录。

~~~powershell
.\run.cmd doctor
.\run.cmd report --project work/site01 --renderer libreoffice
~~~

在项目 delivery 下打开本次新建的版本目录，查看 report.docx、report.pdf 和 qa/review.json。打开 PDF，核对目录页码、中文字体、跨页表头和图例。Writer 根据实际 PDF 的标题书签固化目录，修改正文后需重新运行 report。只需先出 Word 草稿时可使用以下命令。

~~~powershell
.\run.cmd report --project work/site01 --docx-only
~~~
