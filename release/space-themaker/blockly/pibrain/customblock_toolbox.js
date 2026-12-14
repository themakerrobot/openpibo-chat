let toolbox = (lang) => {
  return {
    "kind": "categoryToolbox",
    // "kind": "flyoutToolbox",
    "contents": [

      { // start
        "kind": "category",
        "name": translations['start'][lang],
        "contents": [
          {
            "kind": "block",
            "type": "flag_event",
          },
        ],
        "colour": color_type['start'],
        "cssConfig": {
          "icon": "customIcon fa-solid fa-circle-play"
        }
      },     
      {
        "kind": "sep",
      },
      { // Logic
        "kind": "category",
        "colour": '#9C81BA',
        "name": translations['logic'][lang],
        "cssConfig": {
          "icon": "customIcon fa fa-bars-staggered"
        },
        "contents": [
          {
            "kind": "block",
            "type": "controls_if"
          },
          {
            "kind": "block",
            "type": "logic_compare"
          },
          {
            "kind": "block",
            "type": "logic_operation"
          },
          {
            "kind": "block",
            "type": "logic_negate"
          },
          {
            "kind": "block",
            "type": "logic_boolean"
          },
          {
            "kind": "block",
            "type": "logic_null"
          },
          {
            "kind": "block",
            "type": "logic_ternary"
          }
        ],
        // "categorystyle": "logic_category"
      },
      { // Loops
        "kind": "category",
        "colour": '#629A66',
        "name": translations['loops'][lang],
        "cssConfig": {
          "icon": "customIcon fa fa-arrows-spin"
        },
        "contents": [
          {
            "kind": "block",
            "type": "controls_repeat_ext",
            "inputs": {
              "TIMES": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "10"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "controls_whileUntil"
          },
          {
            "kind": "block",
            "type": "controls_for",
            "inputs": {
              "FROM": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "1"
                  }
                }
              },
              "TO": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                  "NUM": "10"
                  }
                }
              },
              "BY": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "1"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "controls_forEach"
          },
          {
            "kind": "block",
            "type": "controls_flow_statements"
          }
        ],
        // "categorystyle": "loop_category"
      },
      { // Math
        "kind": "category",
        "colour": '#0191F2',
        "name": translations['math'][lang],
        "cssConfig": {
          "icon": "customIcon fa fa-square-root-variable"
        },
        "contents": [
          {
            "kind": "block",
            "type": "math_number",
            "fields": {
              "NUM": "123"
            }
          },
          {
            "kind": "block",
            "type": "math_arithmetic",
            "inputs": {
              "A": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "1"
                  }
                }
              },
              "B": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "1"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "math_single",
            "inputs": {
              "NUM": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "9"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "math_trig",
            "inputs": {
              "NUM": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "45"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "math_constant"
          },
          {
            "kind": "block",
            "type": "math_number_property",
            "inputs": {
              "NUMBER_TO_CHECK": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "math_round",
            "inputs": {
              "NUM": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "3.1"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "math_on_list"
          },
          {
            "kind": "block",
            "type": "math_modulo",
            "inputs": {
              "DIVIDEND": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "64"
                  }
                }
              },
              "DIVISOR": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "10"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "math_constrain",
            "inputs": {
              "VALUE": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "50"
                  }
                }
              },
              "LOW": {
                "shadow": {
                "type": "math_number",
                  "fields": {
                    "NUM": "1"
                  }
                }
              },
              "HIGH": {
                "shadow": {
                "type": "math_number",
                  "fields": {
                  "NUM": "100"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "math_random_int",
            "inputs": {
              "FROM": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "1"
                  }
                }
              },
              "TO": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "100"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "math_random_float"
          },
          {
            "kind": "block",
            "type": "math_atan2",
            "inputs": {
              "X": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "1"
                  }
                }
              },
              "Y": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "1"
                  }
                }
              }
            }
          }      
        ],
        // "categorystyle": "math_category"
      },
      { // Text
        "kind": "category",
        "colour": '#C18008',
        "name": translations['text'][lang],
        "cssConfig": {
          "icon": "customIcon fa fa-t"
        },
        "contents": [
          {
            "kind": "block",
            "type": "text"
          },
          {
            "kind": "block",
            "type": "text_join"
          },
          {
            "kind": "block",
            "type": "text_print",
            "inputs": {
              "TEXT": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["abc"][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_prompt_ext",
            "inputs": {
              "TEXT": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": ""
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_append",
            "inputs": {
              "TEXT": {
                "shadow": {
                  "type": "text"
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_length",
            "inputs": {
              "VALUE": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["abc"][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_isEmpty",
            "inputs": {
              "VALUE": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": null
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_indexOf",
            "inputs": {
              "VALUE": {
                "block": {
                  "type": "variables_get",
                  "fields": {
                    "VAR": "{textVariable}"
                  }
                }
              },
              "FIND": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["abc"][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_charAt",
            "inputs": {
              "VALUE": {
                "block": {
                  "type": "variables_get",
                  "fields": {
                    "VAR": "{textVariable}"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_getSubstring",
            "inputs": {
              "STRING": {
                "block": {
                  "type": "variables_get",
                  "fields": {
                    "VAR": "{textVariable}"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_changeCase",
            "inputs": {
              "TEXT": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["abc"][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_trim",
            "inputs": {
              "TEXT": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["abc"][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_count",
            "inputs": {
              "SUB": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["a"][lang]
                  }
                }
              },
              "TEXT": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["abc"][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_replace",
            "inputs": {
              "FROM": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["b"][lang]
                  }
                }
              },
              "TO": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["c"][lang]
                  }
                }
              },
              "TEXT": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["abc"][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "text_reverse",
            "inputs": {
              "TEXT": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["abc"][lang]
                  }
                }
              }
            }
          },
        ],
        // "categorystyle": "text_category"
      },
      { // Lists
        "kind": "category",
        "colour": '#099D93',
        "name": translations['lists'][lang],
        "cssConfig": {
          "icon": "customIcon fa fa-list"
        },
        "contents": [
          {
            "kind": "block",
            "type": "lists_create_with",
            "extraState": {
              "itemCount": 0
            }
          },
          {
            "kind": "block",
            "type": "lists_create_with"
          },
          {
            "kind": "block",
            "type": "lists_repeat",
            "inputs": {
              "NUM": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "5"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "lists_length"
          },
          {
            "kind": "block",
            "type": "lists_isEmpty"
          },
          {
            "kind": "block",
            "type": "lists_indexOf",
            "inputs": {
              "VALUE": {
                "block": {
                  "type": "variables_get",
                  "fields": {
                    "VAR": "{listVariable}"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "lists_getIndex",
            "inputs": {
              "VALUE": {
                "block": {
                  "type": "variables_get",
                  "fields": {
                    "VAR": "{listVariable}"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "lists_setIndex",
            "inputs": {
              "LIST": {
                "block": {
                  "type": "variables_get",
                  "fields": {
                    "VAR": "{listVariable}"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "lists_getSublist",
            "inputs": {
              "LIST": {
                "block": {
                  "type": "variables_get",
                  "fields": {
                    "VAR": "{listVariable}"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "lists_split",
            "inputs": {
              "DELIM": {
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": ","
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "lists_sort"
          },
          {
            "kind": "block",
            "type": "lists_reverse"
          },
        ],
        // "categorystyle": "list_category"
      },
      { // Colour
        "kind": "category",
        "colour": '#B47E84',
        "name": translations['colour'][lang],
        "cssConfig": {
          "icon": "customIcon fa fa-palette"
        },
        "contents": [
          {
            "kind": "block",
            "type": "colour_picker"
          },
          {
            "kind": "block",
            "type": "colour_random"
          },
          {
            "kind": "block",
            "type": "colour_rgb",
            "inputs": {
              "RED": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "100"
                  }
                }
              },
              "GREEN": {
                "shadow": {
                  "type": "math_number",
                    "fields": {
                  "NUM": "50"
                  }
                }
              },
              "BLUE": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "colour_blend",
            "inputs": {
              "COLOUR1": {
                "shadow": {
                  "type": "colour_picker",
                  "fields": {
                    "COLOUR": "#ff0000"
                  }
                }
              },
              "COLOUR2": {
                "shadow": {
                  "type": "colour_picker",
                  "fields": {
                    "COLOUR": "#3333ff"
                  }
                }
              },
              "RATIO": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0.5"
                  }
                }
              }
            }
          }
        ],
        // "categorystyle": "colour_category"
      },
      {
        "kind": "sep"
      },
      { // Variables
        "kind": "category",
        "colour": '#CF7273',
        "name": translations['variables'][lang],
        "contents": [],
        "custom": "VARIABLE",
        // "categorystyle": "variable_category",
        "cssConfig": {
          "icon": "customIcon fa fa-v"
        }
      },
      { // Functions
        "kind": "category",
        "colour": '#968A86',
        "name": translations['functions'][lang],
        "contents": [],
        "custom": "PROCEDURE",
        // "categorystyle": "procedure_category",
        "cssConfig": {
          "icon": "customIcon fa fa-florin-sign"
        }
      },
      {
        "kind": "sep",
      },
      { // Audio
        "kind": "category",
        "name": translations['audio'][lang],
        "contents": [
          {
            "kind": "block",
            "type": "audio_play_dynamic",
            "inputs":{
              "volume": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "80"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "audio_play",
            "inputs":{
              "filename":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "audio"
                    // "TEXT": translations['audio_filename'][lang]
                  }
                }
              },
              "volume": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "80"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "audio_stop",
          },
          {
            "kind": "block",
            "type": "audio_record",
            "inputs":{
              "filename":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "audio"
                    // "TEXT": translations['audio_filename'][lang]
                  }
                }
              },
              "timeout": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "5"
                  }
                }
              }
            }
          }
        ],
        "colour": color_type["audio"],
        "cssConfig": {
          "icon": "customIcon fa-solid fa-music"
        }
      },
      { // Collect
        "kind": "category",
        "name": translations['collect'][lang],
        "contents": [
          {
            "kind": "block",
            "type": "wikipedia_search",
            "inputs":{
              "topic":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations['robot'][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "weather_forecast",
          },
          {
            "kind": "block",
            "type": "weather_search",
          },
          {
            "kind": "block",
            "type": "news_search",
          },
        ],
        "colour": color_type["collect"],
        "cssConfig": {
          "icon": "customIcon fa-solid fa-magnifying-glass-chart"
        }
      },
      { // Device
        "kind": "category",
        "name": translations['device'][lang],
        "contents": [
          // {
          //   "kind": "block",
          //   "type": "device_eye_on",
          //   "disabled":"true",
          //   "inputs":{
          //     "val0": {
          //       "shadow": {
          //         "type": "math_number",
          //         "fields": {
          //           "NUM": "0"
          //         }
          //       }
          //     },
          //     "val1": {
          //       "shadow": {
          //         "type": "math_number",
          //         "fields": {
          //           "NUM": "0"
          //         }
          //       }
          //     },
          //     "val2": {
          //       "shadow": {
          //         "type": "math_number",
          //         "fields": {
          //           "NUM": "0"
          //         }
          //       }
          //     },
          //     "val3": {
          //       "shadow": {
          //         "type": "math_number",
          //         "fields": {
          //           "NUM": "0"
          //         }
          //       }
          //     },
          //     "val4": {
          //       "shadow": {
          //         "type": "math_number",
          //         "fields": {
          //           "NUM": "0"
          //         }
          //       }
          //     },
          //     "val5": {
          //       "shadow": {
          //         "type": "math_number",
          //         "fields": {
          //           "NUM": "0"
          //         }
          //       }
          //     }
          //   }
          // },
          // {
          //   "kind": "block",
          //   "type": "device_eye_colour_on",
          //   "disabled":"true",
          //   "inputs":{
          //     "left":{
          //       "shadow": {
          //         "type": "variables_get",
          //       }
          //     },
          //     "right":{
          //       "shadow": {
          //         "type": "variables_get",
          //       }
          //     }
          //   }
          // },
          // {
          //   "kind": "block",
          //   "type": "device_get_dc",
          //   "disabled":"true",
          // },
          // {
          //   "kind": "block",
          //   "type": "device_get_battery",
          //   "disabled":"true",
          // },
          // {
          //   "kind": "block",
          //   "type": "device_get_system",
          //   "disabled":"true",
          // },
          // {
          //   "kind": "block",
          //   "type": "device_get_pir",
          //   "disabled":"true",
          // },
          // {
          //   "kind": "block",
          //   "type": "device_get_touch",
          //   "disabled":"true",
          // },
          // {
          //   "kind": "block",
          //   "type": "device_get_button",
          //   "disabled":"true",
          // },
          {
            "kind": "block",
            "type": "device_pibrain_button",
            //"disabled":"true",
          },
          {
            "kind": "block",
            "type": "device_pibrain_led_on",
            //"disabled":"true",
            "inputs":{
              "val0": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "val1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "val2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "device_pibrain_led_colour_on",
            //"disabled":"true",
            "inputs":{
              "color":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "device_pibrain_led_off",
          },
          {
            "kind": "block",
            "type": "device_pibrain_uart_init",
          },
          {
            "kind": "block",
            "type": "device_pibrain_uart_send",
            "inputs":{
              "command":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": ""
                    // "TEXT": translations['image_filename'][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "device_pibrain_uart_close",
          },
        ],
        "colour": color_type["device"],
        "cssConfig": {
          "icon": "customIcon fa-solid fa-walkie-talkie"
        }
      },
      // { // Motion
      //   "kind": "category",
      //   "name": translations['motion'][lang],
      //   "hidden":"true",
      //   "contents": [
      //     {
      //       "kind": "block",
      //       "type": "motion_get_motion",
      //     },
      //     {
      //       "kind": "block",
      //       "type": "motion_get_mymotion",
      //     },
      //     {
      //       "kind": "block",
      //       "type": "motion_set_motion_dropdown",
      //       "inputs":{
      //         "cycle": {
      //           "shadow": {
      //             "type": "math_number",
      //             "fields": {
      //               "NUM": "1"
      //             }
      //           }
      //         }
      //       }
      //     },
      //     {
      //       "kind": "block",
      //       "type": "motion_set_motion",
      //       "inputs":{
      //         "name":{
      //           "shadow": {
      //             "type": "text",
      //             "fields": {
      //               "TEXT": "wave1"
      //             }
      //           }
      //         },
      //         "cycle": {
      //           "shadow": {
      //             "type": "math_number",
      //             "fields": {
      //               "NUM": "1"
      //             }
      //           }
      //         }
      //       }
      //     },
      //     {
      //       "kind": "block",
      //       "type": "motion_set_mymotion",
      //       "inputs":{
      //         "name":{
      //           "shadow": {
      //             "type": "text",
      //             "fields": {
      //               "TEXT": translations['mymotion'][lang]
      //             }
      //           }
      //         },
      //         "cycle": {
      //           "shadow": {
      //             "type": "math_number",
      //             "fields": {
      //               "NUM": "1"
      //             }
      //           }
      //         }
      //       }
      //     },
      //     {
      //       "kind": "block",
      //       "type": "motion_init_motion",
      //     },
      //     {
      //       "kind": "block",
      //       "type": "motion_set_motor",
      //       "inputs":{
      //         "pos": {
      //           "shadow": {
      //             "type": "math_number",
      //             "fields": {
      //               "NUM": "0"
      //             }
      //           }
      //         }
      //       }
      //     },
      //     {
      //       "kind": "block",
      //       "type": "motion_set_speed",
      //       "inputs":{
      //         "val": {
      //           "shadow": {
      //             "type": "math_number",
      //             "fields": {
      //               "NUM": "40"
      //             }
      //           }
      //         }
      //       }
      //     },
      //     {
      //       "kind": "block",
      //       "type": "motion_set_acceleration",
      //       "inputs":{
      //         "val": {
      //           "shadow": {
      //             "type": "math_number",
      //             "fields": {
      //               "NUM": "0"
      //             }
      //           }
      //         }
      //       }
      //     },
      //     {
      //       "kind": "block",
      //       "type": "motion_set_motors",
      //       "inputs":{
      //         "val_list":{
      //           "shadow": {
      //             "type": "text",
      //             "fields": {
      //               "TEXT": "0,0,0,0,0,0,0,0,0,0"
      //             }
      //           }
      //         },
      //         "time": {
      //           "shadow": {
      //             "type": "math_number",
      //             "fields": {
      //               "NUM": "1000"
      //             }
      //           }
      //         }
      //       }
      //     },
      //   ],
      //   "colour": color_type["motion"],
      //   "cssConfig": {
      //     "icon": "customIcon fa-solid fa-person-walking"
      //   }
      // },
      { // Oled
        "kind": "category",
        "name": translations['oled'][lang],
        "contents": [
          {
            "kind": "block",
            "type": "oled_set_font",
            "inputs":{
              "size": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "30"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "oled_draw_text",
            "inputs":{
              "x": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "text":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations['sample_text'][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "oled_draw_image_dynamic",
          },
          {
            "kind": "block",
            "type": "oled_draw_image",
            "inputs":{
              "filename":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "image"
                    // "TEXT": translations['image_filename'][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "oled_draw_data",
            "inputs":{
              "img":{
                "shadow":{
                  "type":"variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "oled_draw_rectangle",
            "inputs":{
              "x1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "x2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "oled_draw_ellipse",
            "inputs":{
              "x1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "x2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "oled_draw_line",
            "inputs":{
              "x1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "x2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "oled_invert",
          },
          {
            "kind": "block",
            "type": "oled_show",
          },
          {
            "kind": "block",
            "type": "oled_clear",
          },
        ],
        "colour": color_type["oled"],
        "cssConfig": {
          "icon": "customIcon fa-solid fa-display"
        }
      },
      { // Speech
        "kind": "category",
        "name": translations['speech'][lang],
        "contents": [
          // speech_stt — 마이크가 있는 보드에서만 소리가 들어온다(261130). 없는 보드는 빈 글자
          {
            "kind": "block",
            "type": "speech_stt",
            "inputs":{
              "timeout": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "5"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "speech_tts",
            "inputs":{
              "text":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations['sample_text'][lang]
                  }
                }
              },
              "filename":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "audio"   // 소리 블록과 같은 기본 이름(261102) — 만든 파일을 바로 [소리 재생]으로 틀 수 있게
                    // "TEXT": translations['audio_filename'][lang]
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "speech_tts_play",
            "inputs":{
              "text":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations['sample_text'][lang]
                  }
                }
              },
              "volume": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "80"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "speech_set_llm_model",
            "fields": { "model": "themaker-ko" }
          },
          {
            "kind": "block",
            "type": "speech_start_llm",
          },
          {
            "kind": "block",
            "type": "speech_call_llm",
            "inputs":{
              "text":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations['sample_text'][lang]
                  }
                }
              },
              "system_prompt":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": ""
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "speech_stop_llm",
          },
        ],
        "colour": color_type["speech"],
        "cssConfig": {
          "icon": "customIcon fa-solid fa-comment-dots"
        }
      },
      { // Vision
        "kind": "category",
        "name": translations['vision'][lang],
        "contents": [
          {
            "kind": "block",
            "type": "vision_read",
          },
          {
            "kind": "block",
            "type": "vision_imread_dynamic",
          },
          {
            "kind": "block",
            "type": "vision_imread",
            "inputs":{
              "filename":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "image"
                    // "TEXT": translations["image_filename"][lang]
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_create_matte",
            "inputs":{
              "color":{
                "shadow":{
                  "type":"variables_get",
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_imwrite",
            "inputs":{
              "filename":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "image"
                    // "TEXT": translations["image_filename"][lang]
                  }
                }
              },
              "img":{
                "shadow":{
                  "type":"variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_imshow_to_ide",
            "inputs":{
              "img":{
                "shadow":{
                  "type":"variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_imshow_to_oled",
            "inputs":{
              "img":{
                "shadow":{
                  "type":"variables_get",
                }
              }
            }
          },          
          {
            "kind": "block",
            "type": "vision_rectangle",
            "inputs":{
              "img":{
                "shadow":{
                  "type":"variables_get",
                }
              },
              "x1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "x2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "color":{
                "shadow":{
                  "type":"variables_get",
                  "fields": { "VAR": { "name": lang === 'en' ? 'item' : '색상' } },
                }
              },
              "tickness": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "2"
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_circle",
            "inputs":{
              "img":{
                "shadow":{
                  "type":"variables_get",
                }
              },
              "x": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "r": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "color":{
                "shadow":{
                  "type":"variables_get",
                  "fields": { "VAR": { "name": lang === 'en' ? 'item' : '색상' } },
                }
              },
              "tickness": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "2"
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_line",
            "inputs":{
              "img":{
                "shadow":{
                  "type":"variables_get",
                }
              },
              "x1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "x2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "color":{
                "shadow":{
                  "type":"variables_get",
                  "fields": { "VAR": { "name": lang === 'en' ? 'item' : '색상' } },
                }
              },
              "tickness": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "2"
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_text",
            "inputs":{
              "img":{
                "shadow":{
                  "type":"variables_get",
                }
              },
              "text":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations["sample_text"][lang]
                  }
                }
              },
              "x": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "size": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "30"
                  }
                }
              },
              "color":{
                "shadow":{
                  "type":"variables_get",
                  "fields": { "VAR": { "name": lang === 'en' ? 'item' : '색상' } },
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_transfer",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_resize",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "w": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "100"
                  }
                }
              },
              "h": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "100"
                  }
                }
              },              
            }
          },
          {
            "kind": "block",
            "type": "make_bitmap_6x8",
          },
          {
            "kind": "block",
            "type": "make_bitmap_8x4",
          },
          {
            "kind": "block",
            "type": "make_bitmap_8x8",
          },

        ],
        "colour": color_type["vision"],
        "cssConfig": {
          "icon": "customIcon fa-solid fa-camera-retro"
        }
      },
      { // recognition
        "kind": "category",
        "name": translations['recognition'][lang],
        "contents": [
          {
            "kind": "block",
            "type": "vision_face_detect",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_face_detect_vis",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_face_analyze",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_face_analyze_vis",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },         
          {
            "kind": "block",
            "type": "vision_face_landmark",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_face_landmark_vis",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_face_mesh",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_face_mesh_vis",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_facedb"
          },          
          {
            "kind": "block",
            "type": "vision_facedb_train",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "name":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "pibo"
                    // "TEXT": translations["image_filename"][lang]
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_facedb_delete",
            "inputs":{
              "name":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "pibo"
                    // "TEXT": translations["image_filename"][lang]
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_facedb_recognize",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_facedb_save",
            "inputs":{
              "filename":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "facedb"
                    // "TEXT": translations["image_filename"][lang]
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_facedb_load",
            "inputs":{
              "filename":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "facedb"
                    // "TEXT": translations["image_filename"][lang]
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_object_load_ext",
            "inputs":{
              "filename":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "job1"
                  }
                }
              },
            }
          }, 
          {
            "kind": "block",
            "type": "vision_object",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_object_raw",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_object_vis",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },          
          {
            "kind": "block",
            "type": "vision_qr",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_qr_raw",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_qr_vis",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_pose",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_pose_vis",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_analyze_pose",
            "inputs":{
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          // {
          //   "kind": "block",
          //   "type": "vision_classification",
          //   "inputs":{
          //     "img":{
          //       "shadow": {
          //         "type": "variables_get",
          //       }
          //     }
          //   }
          // },
          {
            "kind": "block",
            "type": "vision_hand_gesture_load",
          },
          {
            "kind": "block",
            "type": "vision_hand_gesture_load_ext",
            "inputs":{
              "filename":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "gesture_recognizer"
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_hand_gesture",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_hand_gesture_vis",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },  
          {
            "kind": "block",
            "type": "vision_marker_detect",
            "inputs":{
              "img":{
                "shadow":{
                  "type":"variables_get",
                }
              },
              "length": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "5"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_marker_detect_vis",
            "inputs":{
              "img":{
                "shadow":{
                  "type":"variables_get",
                }
              },
              "v":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_load_cf",
            "inputs":{
              // 분류기에서 저장한 모델 폴더 이름 (/home/pi/mymodel/<이름>). 종류 이름은 모델 폴더 안에 들어 있다
              "modelpath":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations['cf_model_default'][lang]
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "vision_predict_cf",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "vision_predict_cf_vis",
            "inputs":{
              "img":{
                "shadow": {
                  "type": "variables_get",
                }
              }
            }
          },
        ],
        "colour": color_type["recognition"],
        "cssConfig": {
          "icon": "customIcon fa-solid fa-magnifying-glass"
        }
      },
      { // Utils
        "kind": "category",
        "name": translations['utils'][lang],
        "contents": [
          {
            "kind": "block",
            "type": "utils_sleep",
            "inputs":{
              "time": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "1"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "utils_time",
          },
          {
            "kind": "block",
            "type": "utils_current_time",
          },
          {
            "kind": "block",
            "type": "utils_include",
          },
          {
            "kind": "block",
            "type": "utils_dict_get",
            "inputs":{
              "dictionary":{
                "shadow":{
                  "type":"variables_get",
                  "fields": { "VAR": { "name": lang === 'en' ? 'my_dict' : '사전' } },
                }
              },
              "keyname":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations['keyname'][lang]
                  }
                }
              },
            }
          },
          {
            "kind": "block",
            "type": "utils_dict_set",
            "inputs":{
              "dictionary":{
                "shadow":{
                  "type":"variables_get",
                  "fields": { "VAR": { "name": lang === 'en' ? 'my_dict' : '사전' } },
                }
              },
              "keyname":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations['keyname'][lang]
                  }
                }
              },
            }
          },
          // 빈 사전은 값 블록이라 따로 꺼내면 끼울 자리 없이 떠 있었다(261029, 사용자) — [사전 변수 = 빈 사전] 으로 끼워서 꺼내게 한다
          {
            "kind": "block",
            "type": "variables_set",
            "fields": { "VAR": { "name": lang === 'en' ? 'my_dict' : '사전' } },
            "inputs": { "VALUE": { "block": { "type": "utils_dict_create" } } }
          },

          {
            "kind": "block",
            "type": "utils_array_slice_set",
            "inputs":{
              "arr":{
                "shadow":{
                  "type":"variables_get",
                }
              },
              "y1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "y2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "x1": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "x2": {
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "0"
                  }
                }
              },
              "value":{
                "shadow":{
                  "type":"variables_get",
                }
              },
            }
          },

          {
            "kind": "block",
            "type": "utils_check_path",
            "inputs":{
              "path":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": translations['path'][lang]
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "utils_typecast_string",
            "inputs":{
              "value":{
                "shadow": {
                  "type": "math_number",
                  "fields": {
                    "NUM": "1"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "utils_typecast_number",
            "inputs":{
              "value":{
                "shadow": {
                  "type": "text",
                  "fields": {
                    "TEXT": "1"
                  }
                }
              }
            }
          },
          {
            "kind": "block",
            "type": "utils_calculate_angle",
            "inputs":{
              "p1":{
                "shadow":{
                  "type":"variables_get",
                }
              },
              "p2":{
                "shadow":{
                  "type":"variables_get",
                }
              },
              "p3":{
                "shadow":{
                  "type":"variables_get",
                }
              }                            
            }
          }
        ],
        "colour": color_type["utils"],
        "cssConfig": {
          "icon": "customIcon fa-solid fa-toolbox"
        }
      },
    ]
  } 
}
const toolbox_en = toolbox('en');
const toolbox_ko = toolbox('ko');
// const toolbox_cn = toolbox('cn');

const toolbox_dict = {
  "en": toolbox_en,
  "ko": toolbox_ko,
  // "cn": toolbox_cn
}
