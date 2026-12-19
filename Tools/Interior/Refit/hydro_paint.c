// 为整个种植格制作可再次编辑的共用 PBR 图集，导出时使用本机 Unreal 预设翻转法线绿通道。
int frame_count = 0;
char *root = "ROOT_HERE";

void channel(char *file, int socket, int mode, int y) {
    int index = script_asset_index(file);
    if (index < 0) {
        printf("缺少材质通道 %s", file);
        return;
    }
    ui_node_t *image = script_material_create_node_at("TEX_IMAGE", -510, y);
    script_material_set_button(image, 0, index);
    script_material_set_button(image, 1, mode);
    ui_node_t *output = script_material_get_node("OUTPUT_MATERIAL_PBR");
    script_material_connect(image, 0, output, socket);
}

void prepare() {
    frame_count = frame_count + 1;
    if (frame_count == 5) {
        script_import_asset(string("%s\\Bake\\base.png", root), false);
        script_import_asset(string("%s\\Bake\\normal.png", root), false);
        script_import_asset(string("%s\\Bake\\occlusion.png", root), false);
        script_import_asset(string("%s\\Bake\\roughness.png", root), false);
        script_import_asset(string("%s\\Bake\\metallic.png", root), false);
    }
    if (frame_count == 11) {
        script_material_create("水培格 · 叶脉与回流釉面");
        channel("base.png",0,2,-570);
        channel("occlusion.png",2,0,-300);
        channel("roughness.png",3,0,-30);
        channel("metallic.png",4,0,240);
        channel("normal.png",5,0,510);
        script_material_update();
    }
    if (frame_count == 17) {
        script_fill_layer();
        script_layer_set_name(script_layer_at(0), "叶脉 · 釉面 · 水位痕");
    }
    if (frame_count == 24) {
        slot_layer_t *new_layer = script_layer_new();
        script_layer_set_name(new_layer, "手工修整");
        script_layer_set(new_layer);
    }
    if (frame_count == 29) {
        project_filepath_set(string("%s\\Hydro.arm",root));
        project_save(false);
    }
    if (frame_count == 33) {
        printf("图层合计 %d", script_layer_count());
    }
    if (frame_count < 39) {
        script_notify_on_next_frame(prepare);
    }
}

void main() {
    script_notify_on_next_frame(prepare);
}
