# 未转变者联机部署脚本

这个脚本并不提供任何联机平台与联机可视化界面，只是帮你自动化的完成相关配置

## 运行环境

你需要安装python来帮你运行脚本

你还需要有Unturned和Unturned Dedicated Server工具，都需要已经在steam上下载安装好

## 运行方式

运行代码，根据代码提示输入相关内容并完成操作

## 注意事项

假如你需要使用模组，你应该把所有模组id（包括被依赖模组）都输入脚本

启动服务器时可能会遇到各种warning，但目前来看不是脚本引发的，只要出现100%加载成功就代表服务器已经启动

你需要保持良好steam网络连接

假如出现了

``` plaintext
src\clientdll\contentupdatecontext.cpp (2036) : Staging library folder not found src\clientdll\contentupdatecontext.cpp (2036) : Staging library folder not found src\clientdll\contentupdatecontext.cpp (2037) : Install library folder not found src\clientdll\contentupdatecontext.cpp (2037) : Install library folder not found
```

等一会应该就可以解决，服务器会继续启动

已经测试可以成功部署运行California2 加州2地图，可能还会有各种bug，后续慢慢更新吧

**AI translated**:

# Unconverted Users Online Deployment Script

This script does not provide any online platforms or online visualization interfaces. It merely helps you automate the process of completing the relevant configurations.

## Operating Environment

You need to install Python to help you run the script.
You also need the Unturned and Unturned Dedicated Server tools. Both of them need to have been downloaded and installed on Steam.

## Operating Mode

Run the code, input the required information as prompted by the code, and complete the operation.

## Important Notes

If you need to use mods, you should input all the mod IDs (including those of dependent mods) into the script.
When starting the server, various warnings may occur. However, at present, it is not caused by the script. As long as 100% loading is successful, it indicates that the server has been started.
You need to maintain a stable internet connection.
Suppose that... occurs

``` plaintext
src\clientdll\contentupdatecontext.cpp (2036) : Staging library folder not found src\clientdll\contentupdatecontext.cpp (2036) : Staging library folder not found src\clientdll\contentupdatecontext.cpp (2037) : Install library folder not found src\clientdll\contentupdatecontext.cpp (2037) : Install library folder not found
```

It should be resolved in a moment. The server will continue to start up.
The California2 map has been tested and can be successfully deployed and run. There might still be various bugs. We will continue to update it gradually in the future.
