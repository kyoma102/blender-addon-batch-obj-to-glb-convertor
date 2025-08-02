
bl_info = {
    "name": "批量OBJ转GLB转换器",
    "author": "Gemini (中文版)",
    "version": (1, 4, 0),
    "blender": (3, 6, 0),
    "location": "3D视图 > 侧边栏 (N面板) > 批量转换",
    "description": "批量将子文件夹中的OBJ模型转换为GLB文件，并进行比例修正和纹理链接。",
    "warning": "",
    "doc_url": "",
    "category": "导入-导出",
}

import bpy
import os

# --- 辅助函数 ---

def clear_scene():
    """
    清除当前场景中的所有网格对象、材质、纹理和图像。
    """
    if bpy.ops.object.select_all.poll():
        bpy.ops.object.select_all(action='DESELECT')
    for obj in bpy.context.scene.objects:
        if obj.type == 'MESH':
            obj.select_set(True)
    if bpy.ops.object.delete.poll():
        bpy.ops.object.delete()
    for block in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images]:
        for item in block:
            if item.users == 0:
                block.remove(item)

# --- 属性组 ---

class BatchConverterProperties(bpy.types.PropertyGroup):
    """存储插件的属性，通过场景访问。"""
    input_dir: bpy.props.StringProperty(
        name="输入目录",
        description="包含模型子文件夹的父目录",
        default="",
        maxlen=1024,
        subtype='DIR_PATH'
    )
    output_dir: bpy.props.StringProperty(
        name="输出目录",
        description="用于保存GLB文件的目录",
        default="",
        maxlen=1024,
        subtype='DIR_PATH'
    )

# --- 操作符 ---

class WM_OT_ShowMessage(bpy.types.Operator):
    """一个简单的操作符，用于显示弹出消息。"""
    bl_idname = "wm.show_message"
    bl_label = "转换状态"
    message: bpy.props.StringProperty(name="消息")
    title: bpy.props.StringProperty(name="标题", default="信息")
    icon: bpy.props.StringProperty(name="图标", default='INFO')

    def execute(self, context):
        self.report({'INFO'}, self.message)
        return {'FINISHED'}

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=350)

    def draw(self, context):
        layout = self.layout
        row = layout.row()
        row.label(text=self.message, icon=self.icon)

class OBJECT_OT_BatchConvert(bpy.types.Operator):
    """执行批量转换的主要操作符。"""
    bl_idname = "object.batch_convert_obj_to_glb"
    bl_label = "开始批量转换"
    bl_description = "开始从OBJ到GLB的批量转换"

    @classmethod
    def poll(cls, context):
        props = context.scene.batch_converter_props
        return props.input_dir and props.output_dir

    def execute(self, context):
        # --- 开始诊断 ---
        print("\n--- 开始批量转换 ---")
        
        # --- 检查所需的操作符是否可用 ---
        obj_available = hasattr(bpy.ops.wm, 'obj_import') or hasattr(bpy.ops.import_scene, 'obj')
        gltf_available = hasattr(bpy.ops.export_scene, 'gltf')
        
        if not obj_available:
            self.report({'ERROR'}, "此Blender版本中OBJ导入器不可用")
            return {'CANCELLED'}
        
        if not gltf_available:
            self.report({'ERROR'}, "此Blender版本中GLTF导出器不可用")
            return {'CANCELLED'}
        
        print("OBJ和GLTF操作符可用。")

        props = context.scene.batch_converter_props
        input_dir = bpy.path.abspath(props.input_dir)
        output_dir = bpy.path.abspath(props.output_dir)

        print(f"1. 输入目录 (原始): {props.input_dir}")
        print(f"   输出目录 (原始): {props.output_dir}")
        print(f"2. 输入目录 (绝对): {input_dir}")
        print(f"   输出目录 (绝对): {output_dir}")

        if not os.path.isdir(input_dir):
            self.report({'ERROR'}, f"找不到输入目录: {input_dir}")
            print(f"错误: 在 {input_dir} 找不到输入目录")
            return {'CANCELLED'}
        if not os.path.isdir(output_dir):
            os.makedirs(output_dir)
            print(f"3. 输出目录不存在。已创建: {output_dir}")

        try:
            subfolders = [d for d in os.listdir(input_dir) if os.path.isdir(os.path.join(input_dir, d))]
            print(f"4. 找到 {len(subfolders)} 个潜在的子文件夹: {subfolders}")
        except Exception as e:
            self.report({'ERROR'}, f"无法读取子文件夹。错误: {e}")
            print(f"错误: 无法读取子文件夹。{e}")
            return {'CANCELLED'}
            
        if not subfolders:
            self.report({'WARNING'}, "在输入目录中找不到子文件夹。")
            print("警告: 找不到子文件夹。")
            return {'CANCELLED'}

        conversion_count = 0
        
        print("\n--- 正在处理子文件夹 ---")
        for folder_name in subfolders:
            current_model_dir = os.path.join(input_dir, folder_name)
            print(f"\n5. 正在处理文件夹: '{folder_name}'")
            print(f"   - 正在搜索: {current_model_dir}")

            try:
                files_in_dir = os.listdir(current_model_dir)
                print(f"   - 找到的文件: {files_in_dir}")
                obj_file = next((f for f in files_in_dir if f.lower().endswith('.obj')), None)
            except Exception as e:
                print(f"   - 在 '{current_model_dir}' 中列出文件时出错。正在跳过。错误: {e}")
                continue

            if not obj_file:
                print(f"   - !!! 在 '{folder_name}' 中找不到 .obj 文件。正在跳过。")
                continue
            
            print(f"   - 找到 .obj 文件: '{obj_file}'")
            obj_filepath = os.path.join(current_model_dir, obj_file)
            
            clear_scene()

            try:
                print(f"6. 正在导入: {obj_filepath}")
                if hasattr(bpy.ops.wm, 'obj_import'):
                    bpy.ops.wm.obj_import(filepath=obj_filepath)
                else:
                    bpy.ops.import_scene.obj(filepath=obj_filepath)
            except Exception as e:
                print(f"   - !!! 导入 '{obj_filepath}' 失败。错误: {e}")
                continue

            # --- 开始纹理链接修复 ---
            print("   - 正在尝试链接纹理...")
            texture_file = next((f for f in os.listdir(current_model_dir) if f.lower().endswith(('.png', '.jpg', '.jpeg'))), None)
            if texture_file:
                texture_filepath = os.path.join(current_model_dir, texture_file)
                print(f"   - 找到纹理: {texture_filepath}")
                for obj in bpy.context.selected_objects:
                    if obj.type == 'MESH':
                        for mat_slot in obj.material_slots:
                            if mat_slot.material:
                                mat = mat_slot.material
                                print(f"     - 正在处理材质: '{mat.name}'")
                                mat.use_nodes = True
                                nodes = mat.node_tree.nodes
                                links = mat.node_tree.links
                                principled_bsdf = nodes.get('Principled BSDF')
                                if principled_bsdf:
                                    tex_image_node = nodes.new('ShaderNodeTexImage')
                                    tex_image_node.location = principled_bsdf.location[0] - 400, principled_bsdf.location[1]
                                    try:
                                        tex_image_node.image = bpy.data.images.load(texture_filepath)
                                        print(f"     - 已将图像 '{texture_filepath}' 加载到节点中。")
                                        links.new(tex_image_node.outputs['Color'], principled_bsdf.inputs['Base Color'])
                                        print("     - 已将图像纹理链接到基础颜色。")
                                    except Exception as e:
                                        print(f"     - !!! 加载或链接纹理失败。错误: {e}")
                                        nodes.remove(tex_image_node)
            # --- 结束纹理链接修复 ---

            if bpy.context.selected_objects:
                if bpy.context.object and bpy.context.object.mode != 'OBJECT':
                    bpy.ops.object.mode_set(mode='OBJECT')
                bpy.ops.transform.resize(value=(0.001, 0.001, 0.001))
                bpy.ops.object.transform_apply(scale=True, location=False, rotation=False)
                print("   - 已调整大小并应用变换。")

            output_filename = f"{folder_name}.glb"
            output_filepath = os.path.join(output_dir, output_filename)

            try:
                print(f"7. 正在导出到: {output_filepath}")
                bpy.ops.export_scene.gltf(
                    filepath=output_filepath, 
                    export_format='GLB', 
                    use_selection=False,
                    export_image_format='AUTO',
                    export_texture_dir='',
                    export_apply=True
                )
                print(f"   - 已成功转换并保存。")
                conversion_count += 1
            except Exception as e:
                print(f"   - !!! 导出 '{output_filepath}' 失败。错误: {e}")

        print("\n--- 转换完成 ---")
        message = f"批量转换完成。{conversion_count}/{len(subfolders)} 个模型已处理。"
        print(message)
        bpy.ops.wm.show_message('INVOKE_DEFAULT', title="成功", message=message, icon='CHECKMARK')
        
        # 切换到材质预览模式
        for area in bpy.context.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.shading.type = 'MATERIAL'
                        print("已切换到材质预览模式。")
                        break
                break
                
        return {'FINISHED'}

# --- UI 面板 ---

class VIEW3D_PT_BatchConverterPanel(bpy.types.Panel):
    """在3D视图的侧边栏中创建一个面板。"""
    bl_label = "批量 OBJ 转 GLB"
    bl_idname = "VIEW3D_PT_batch_converter"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = '批量转换'

    def draw(self, context):
        layout = self.layout
        props = context.scene.batch_converter_props

        box = layout.box()
        box.label(text="1. 选择目录", icon='FILE_FOLDER')
        box.prop(props, "input_dir")
        box.prop(props, "output_dir")

        layout.separator()

        box = layout.box()
        box.label(text="2. 开始处理", icon='PLAY')
        row = box.row()
        row.scale_y = 1.5
        row.enabled = bool(props.input_dir and props.output_dir)
        row.operator("object.batch_convert_obj_to_glb", icon='EXPORT')

# --- 注册 (正确模式) ---

classes = (
    BatchConverterProperties,
    WM_OT_ShowMessage,
    OBJECT_OT_BatchConvert,
    VIEW3D_PT_BatchConverterPanel,
)

def register():
    print("正在注册批量OBJ转GLB转换器...")
    for cls in classes:
        bpy.utils.register_class(cls)
    
    bpy.types.Scene.batch_converter_props = bpy.props.PointerProperty(type=BatchConverterProperties)
    print("注册完成。")

def unregister():
    print("正在注销批量OBJ转GLB转换器...")
    if hasattr(bpy.types.Scene, 'batch_converter_props'):
        del bpy.types.Scene.batch_converter_props

    for cls in reversed(classes):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
    print("注销完成。")

if __name__ == "__main__":
    try:
        unregister()
    except Exception as e:
        pass

    register()
