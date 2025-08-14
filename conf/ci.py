import jenkins


class Jenkins:
    def __init__(self, base_url, username, api_token):
        self.server = jenkins.Jenkins(base_url, username=username, password=api_token)

    def get_job_info(self, job_name):
        """获取 Jenkins 任务的信息"""
        return self.server.get_job_info(job_name)

    def build_job(self, job_name, params=None):
        """构建 Jenkins 任务"""
        if params:
            self.server.build_job(job_name, params)
        else:
            self.server.build_job(job_name)

    def get_last_build_info(self, job_name):
        """获取 Jenkins 任务的最新构建信息"""
        last_build_number = self.server.get_job_info(job_name)['lastCompletedBuild']['number']
        return self.server.get_build_info(job_name, last_build_number)

    def get_build_console_output(self, job_name, build_number):
        """获取指定构建的控制台输出"""
        return self.server.get_build_console_output(job_name, build_number)

# 使用示例
if __name__ == "__main__":
    jenkins_instance = Jenkins("http://172.25.176.13:7000", "admin", "Dmtc123*")
    
    job_name = "03.Android_UrlScheme"
    params = {
        "pkg_name": "com.sdu.didi.gsui",
        "job_id": "6514900",
        "platforms": "Android",
        "sys_version": "Android 11",
        "modal": "小米11 Lite",
        "modal": "小米11 Lite",
        "device_id": "ac25f4d3",
        "by": "odin"
    }
    
    # 构建任务
    jenkins_instance.build_job(job_name, params)
    
    # 获取任务信息
    job_info = jenkins_instance.get_job_info(job_name)
    print(f"Job Info: {job_info}")
    
    # 获取最新构建信息
    last_build_info = jenkins_instance.get_last_build_info(job_name)
    print(f"Last Build Info: {last_build_info}")
    
    # 获取最新构建的控制台输出
    build_number = last_build_info['number']
    console_output = jenkins_instance.get_build_console_output(job_name, build_number)
    print(f"Console Output:\n{console_output}")