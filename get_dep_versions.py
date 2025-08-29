# -*- coding: utf-8 -*-
import subprocess
import sys


def get_installed_version(package_name):
    """查询指定包的当前安装版本"""
    try:
        # 调用 pip show 命令，获取包信息（包含版本）
        result = subprocess.run(
            [sys.executable, "-m", "pip", "show", package_name],
            capture_output=True,
            text=True,
            check=True
        )
        # 从输出中提取版本号（查找 "Version: " 开头的行）
        for line in result.stdout.splitlines():
            if line.startswith("Version: "):
                return line.split("Version: ")[1].strip()
        return "unknown"  # 理论上不会触发，pip show 必有 Version
    except subprocess.CalledProcessError:
        # 包未安装（可能是依赖名错误，或环境未激活）
        return "not_installed"
    except Exception as e:
        return f"error: {str(e)}"


if __name__ == "__main__":
    # 读取步骤1生成的 deps.txt（依赖名列表）
    with open("requirements.txt", "r", encoding="utf8") as f:
        packages = [line.strip() for line in f if line.strip()]

    # 查询每个包的版本，生成新的 requirements.txt 内容
    new_requirements = []
    for pkg in packages:
        version = get_installed_version(pkg)
        if version == "not_installed":
            new_requirements.append(f"# {pkg} 未在当前环境安装")
        elif version.startswith("error"):
            new_requirements.append(f"# {pkg} 查询失败: {version}")
        else:
            new_requirements.append(f"{pkg}=={version}")  # 明确版本号：包名==版本

    # 将结果写入新文件（避免覆盖原文件，可先检查）
    with open("requirements_with_versions.txt", "w", encoding="utf8") as f:
        f.write("\n".join(new_requirements))
        f.write("\n")  # 末尾加空行，符合规范

    print("已生成带版本的依赖文件：requirements_with_versions.txt")
    print("内容预览：")
    print("\n".join(new_requirements[:5]) + "...")  # 预览前5行